# Generating Project Info, Dependency, and Test Result Reports with Maven Site

## 1. Problem Statement and Desired Outcomes

A Java project building successfully does not mean the development, QA, or operations team has enough **information to understand and evaluate** the build. Beyond the final JAR/WAR, a quality workflow needs to answer: what are the project's coordinates, who maintains it, what dependencies does it have, which plugins participate in the build, how many tests ran, and where did failures occur.

In Maven, these goals are handled by related yet distinct components:

- **Maven Site Plugin** builds a static documentation/reporting website for the project, typically in `target/site/`.
- **Maven Project Info Reports Plugin** generates project info pages such as summary, dependencies, dependency management, plugins, modules, SCM, and developer/team when the POM has that data.
- **Maven Surefire Plugin** runs unit tests in the `test` phase and produces raw result data, typically `TEST-*.xml` and `*.txt` in `target/surefire-reports/`.
- **Maven Surefire Report Plugin** reads Surefire results and generates a readable HTML page that can be integrated into Maven Site.
- **Maven Dependency Plugin** provides goals to inspect the dependency graph and report on used/undeclared dependencies; it complements rather than replaces Project Info pages.
- If the project has integration tests via **Maven Failsafe Plugin**, data in `target/failsafe-reports/` has its own lifecycle and reporting mechanism and should not be conflated with Surefire unit tests.

This Knowledge lesson focuses on configuring and **accurately interpreting** three report groups: **project info**, **dependencies**, and **test results**. You will build a Java 17 project with one runtime dependency and four JUnit 5 tests, generate an HTML site, automate XML verification, and understand report limitations when integrated into CI.

**Core principle:** HTML is a presentation interface; **the effective POM, resolved dependency graph, fresh test XML from the build run, and Maven exit code** are the evidence to cross-check when evaluating quality.

## 2. Distinguishing Build Lifecycle from Site Lifecycle

Maven has multiple lifecycles. For a `packaging=jar` project, the **default lifecycle** handles compile, unit test, package, verify, install, and deploy; the **site lifecycle** covers generating and publishing project documentation. The two are not synonymous:

```bash
mvn -B test
mvn -B verify
mvn -B site
mvn -B clean verify site
```

Typical meanings:

| Command | Primary function | Outputs to look for |
| --- | --- | --- |
| `mvn test` | Compiles and runs unit tests via Surefire bindings | `target/surefire-reports/TEST-*.xml` |
| `mvn verify` | Runs default lifecycle up to `verify`, including unit tests and packaging | JAR/WAR and test reports; integration checks if configured |
| `mvn site` | Runs site lifecycle to build website and declared reports | `target/site/index.html`, HTML pages |
| `mvn clean verify site` | Cleans previous outputs, runs QA, then builds site | Fresh test data and site pages from the same workspace |

**`mvn site` does not implicitly re-run the `test` phase.** Some report goals may fork another phase when executed, but you must not rely on that in place of an active testing pipeline. If the report plugin is configured with the `report-only` goal, it **does not run tests**, and only reads existing XML files. Therefore, the most verifiable workflow is:

```bash
mvn -B clean verify
mvn -B site
```

Running two separate commands makes it clear whether a failure occurred at compile/test or at HTML rendering. When a single command is needed, `mvn -B clean verify site` expresses the same sequential intent. Do not treat `BUILD SUCCESS` from the site step alone as proof that tests just passed if they did not run in the current job.

### 2.1. Three Different Output Locations

```text
target/
├── classes/                  compiled classes/resources
├── site/                     site HTML and report pages
│   ├── index.html
│   ├── summary.html
│   ├── dependencies.html
│   └── surefire-report.html
├── surefire-reports/          raw unit test data
│   ├── TEST-*.xml
│   └── *.txt
└── site-report-lab-1.0.0.jar application artifact
```

These are **files to look for**, not an exhaustive guaranteed list for every plugin version. Unconfigured reports will not have corresponding pages, and some pages may have different names across versions/plugins. `target/site` is **static documentation output**, not content automatically packaged into the main JAR.

## 3. Three Data Layers to Distinguish

| Layer | Origin | Used for | Limitations |
| --- | --- | --- | --- |
| Project metadata | `pom.xml` and effective POM | GAV, name, description, SCM, developers, licenses, plugin configuration | If the POM lacks a field, the report also lacks it |
| Dependency resolution | `<dependencies>`, `dependencyManagement`, transitive graph | Understanding scopes, versions, direct/transitive dependencies | Does not conclude whether CVEs exist or licenses are permitted |
| Test execution | Surefire/Failsafe XML, logs, and Maven exit code | Test counts, failures/errors/skipped, error details | HTML report does not prove XML data is fresh |

Reports are most useful when data from all three layers comes from the **same source commit, same Maven/JDK, same dependency versions, and same CI run**. If a site is built from an older workspace containing `TEST-*.xml` from a previous build, the test page may show results **not belonging to the commit under evaluation**.

### 3.1. "Green Site" Does Not Equal "Green Tests"

Especially easy mistakes to make:

- `mvn site` can succeed in creating HTML even if the test report section is empty.
- `surefire-report:report-only` can output a page from stale XML without running any tests.
- `-DskipTests` can let packaging pass without generating fresh test results.
- A Dependencies page can render successfully even if the Maven graph contains a version with security vulnerabilities.
- A test report showing `0 failures` with `0 tests` does not prove the application has been tested.

A serious QA gate must check **minimum/expected test count**, **`verify` exit code**, **report freshness**, and alignment with the published artifact.

## 4. Maven Site Plugin: The Website Renderer

**Maven Site Plugin** coordinates the Maven Reporting API and Doxia to generate HTML from project documentation and configured reporting plugins in the POM. Maven Site Plugin version `3.21.0` is compatible with the Maven 3 line per plugin docs; the lesson example uses Maven 3.9.x and JDK 17.

Configure the version under `<build><plugins>`:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-site-plugin</artifactId>
    <version>3.21.0</version>
</plugin>
```

This is a **build plugin** to choose the site renderer/version. It does not determine what content all report pages will have; the report list is normally declared separately in **`<reporting>`**.

### 4.1. Role of the Reporting Section

Configuration skeleton:

```xml
<reporting>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-project-info-reports-plugin</artifactId>
            <version>3.9.0</version>
        </plugin>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-report-plugin</artifactId>
            <version>3.5.5</version>
        </plugin>
    </plugins>
</reporting>
```

This structure allows the site renderer to locate the corresponding Maven reports. To avoid running an unnecessarily broad list of reports, use **`<reportSets>`** to select only the reports serving your goal.

**Do not confuse `<build><plugins>` with `<reporting><plugins>`.** Surefire runs tests via the build lifecycle; Surefire Report displays results via report rendering. The same plugin may have reporting goals, but **declaring it in `build` does not automatically replace `reportSets`**.

### 4.2. Where the Website Is Generated and How to Open It

From the project root:

```bash
mvn -B site
```

Default output is typically:

```text
target/site/index.html
```

Open `target/site/index.html` with a browser or a local static HTTP server if you need to inspect all relative links/assets. You do not need to deploy to the Internet to view a website generated on a development machine.

Do not assume this command automatically uploads the site. **`site` = generate local output**; `site:deploy` relates to site publishing and requires appropriate site distribution config/credentials. In this hands-on lesson, **do not use `site:deploy`**.

## 5. Project Info Reports Plugin: Metadata and Website Pages

The plugin `org.apache.maven.plugins:maven-project-info-reports-plugin:3.9.0` has typical report goals:

| Report ID in `reportSets` | Typical page/meaning |
| --- | --- |
| `summary` | Project Summary: name, description, GAV, build info |
| `dependencies` | Dependencies: direct/transitive, scopes, license metadata, dependency tree |
| `dependency-info` | Maven coordinates in snippet form for consumers |
| `dependency-management` | Dependencies managed in the POM/effective model |
| `plugins` | Build Plugins of the project |
| `plugin-management` | Managed Plugins |
| `modules` | Module list (useful for aggregators) |
| `scm` | Source Code Management if declared in POM |
| `team` | Developers/contributors if declared in POM |
| `licenses` | License metadata declared in POM |
| `issue-management` | Issue tracker configuration |
| `ci-management` | Continuous integration configuration |
| `distribution-management` | Artifact/site distribution info |
| `dependency-convergence` | Dependency convergence report per plugin/version capabilities |

**`dependency-info` is not `dependencies`:** it gives users GAV coordinate snippets to **declare a dependency on the project**, whereas `dependencies` describes **the dependencies that the project uses**.

### 5.1. Selecting Specific Reports Instead of Enabling All

Configuration example to place exactly four project info pages on the Site:

```xml
<reporting>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-project-info-reports-plugin</artifactId>
            <version>3.9.0</version>
            <reportSets>
                <reportSet>
                    <reports>
                        <report>summary</report>
                        <report>dependencies</report>
                        <report>dependency-info</report>
                        <report>plugins</report>
                    </reports>
                </reportSet>
            </reportSets>
        </plugin>
    </plugins>
</reporting>
```

This is a **reporting snippet**, placed once under `<project>`. If a reporting section already exists, merge the plugin/`reportSet` list instead of adding two parallel `<reporting>` blocks.

Benefits: focused output, potentially shorter site build times, and readers do not see empty SCM/team/license pages when the project has not declared that info.

### 5.2. Where Does Project Summary Pull Data From?

POM example:

```xml
<groupId>demo.learning</groupId>
<artifactId>site-report-lab</artifactId>
<version>1.0.0</version>
<packaging>jar</packaging>
<name>Site Report Lab</name>
<description>A Java 17 learning project with Maven reports.</description>
```

The Summary page has a basis for displaying artifact coordinates and project information. If you want complete team/SCM/URL reports, declare real information in the POM; do not invent URLs, emails, or licenses just to make the report have more lines.

**Summary is a description from the POM**, not an application performance report or test history across commits.

### 5.3. What Does the Dependencies Page Show?

With a compile dependency:

```xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.14.0</version>
</dependency>
```

and JUnit test:

```xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.10.2</version>
    <scope>test</scope>
</dependency>
```

The Dependencies page helps inspect compile/test scopes, direct/transitive dependencies, and info supplied by dependency POM metadata. Distinguish:

- **Direct dependency**: declared directly by the project in `<dependencies>`.
- **Transitive dependency**: a dependency of a dependency, brought into the graph by Maven Resolver according to rules/scopes.
- **`dependencyManagement`**: manages version/scope; **does not automatically add** the artifact to the classpath.
- **`test` scope**: dependency needed to compile/run tests, not automatically included in the project's runtime artifact.

License info displayed by the report page reflects **POM metadata**, not a legal audit conclusion, binary license scan, or security assessment. Do not declare something "safe" merely because a Maven page lists `Apache-2.0`.

## 6. Dependency Plugin and Project Info: Two Different Perspectives

Maven Dependency Plugin has goals for CLI and reporting, for example:

```bash
mvn -B org.apache.maven.plugins:maven-dependency-plugin:3.6.1:tree
mvn -B org.apache.maven.plugins:maven-dependency-plugin:3.6.1:list
mvn -B org.apache.maven.plugins:maven-dependency-plugin:3.6.1:analyze
```

- `dependency:tree`: displays the dependency tree resolved by Maven; useful when tracking down transitive artifacts.
- `dependency:list`: lists resolved dependencies per goal configuration.
- `dependency:analyze`: uses bytecode analysis to classify used/undeclared and unused/declared; has limitations with reflection, annotation processing, resources, service loading...
- `dependency:analyze-report`: a **Maven report** that can include used/undeclared analysis results in the Site when added to `<reporting>`.

These goals differ from `project-info-reports:dependencies`, which is an overview documentation report on project dependencies.

### 6.1. When `dependency:tree` and the Dependencies Page Differ in Layout

An HTML page may group by scope/metadata while `dependency:tree` displays a tree structure. Layout differences **do not prove** Maven resolved different artifacts. To investigate, check:

- Was it run on the **same module**?
- Were the same active profiles, settings, and repositories used?
- Were Maven/JDK and plugin versions identical?
- Was `pom.xml`/`dependencyManagement` modified between the two commands?
- Were `test` dependencies included per scope/report configuration?

When comparing, run both on the same commit and in the same environment; do not compare reports from arbitrary builds.

### 6.2. Adding `analyze-report` When Needed

**Optional** configuration snippet, not included in the runnable POM in section 10:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-dependency-plugin</artifactId>
    <version>3.6.1</version>
    <reportSets>
        <reportSet>
            <reports>
                <report>analyze-report</report>
            </reports>
        </reportSet>
    </reportSets>
</plugin>
```

Place this plugin **inside existing `<reporting><plugins>`**. The `analyze-report` goal may require `compile`/`test-compile` outputs and perform an appropriate lifecycle fork if invoked directly. Do not assume every "unused declared" warning is a real error: dependencies used via reflection, `ServiceLoader`, or framework tooling may not show up through bytecode references.

A report stating "used undeclared dependency" is a signal to fix dependency declarations, but it must be verified in context. **Do not arbitrarily delete** JARs just because the analyzer cannot observe static usage.

## 7. Surefire Plugin: Raw Test Data, Not the HTML Site

When a Maven project with `packaging=jar` runs the `test` phase, Maven typically uses **Maven Surefire Plugin** to execute unit tests, including JUnit Jupiter when plugins/dependencies are compatible.

Example pinning version:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>3.5.5</version>
    <configuration>
        <failIfNoTests>true</failIfNoTests>
    </configuration>
</plugin>
```

`failIfNoTests=true` is added in the sample project to **fail if no tests are found**. On a `packaging=pom` aggregator project or a valid module without tests, design an appropriate rule; do not blindly apply the flag in a parent to every module if some modules intentionally lack tests.

Data after `mvn test` typically resides in:

```text
target/surefire-reports/
├── TEST-demo.learning.site.GreetingServiceTest.xml
├── TEST-demo.learning.site.LauncherTest.xml
├── demo.learning.site.GreetingServiceTest.txt
└── demo.learning.site.LauncherTest.txt
```

These are **files illustrating expected names** matching the example's classes/packages; the plugin may add logs, dump files, output redirection, and other files depending on config/failure mode.

### 7.1. What Components Does a `TEST-*.xml` Contain?

XML snippet illustrating the **data format**, not a complete real Surefire file:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<testsuite name="demo.learning.site.GreetingServiceTest"
           tests="3" errors="0" skipped="0" failures="0"
           time="0.015">
    <testcase name="greetsNormalizedName"
              classname="demo.learning.site.GreetingServiceTest"
              time="0.004"/>
    <testcase name="usesDefaultForBlank"
              classname="demo.learning.site.GreetingServiceTest"
              time="0.003"/>
    <testcase name="preservesUnicode"
              classname="demo.learning.site.GreetingServiceTest"
              time="0.003"/>
</testsuite>
```

Important attributes:

| Attribute/element | Meaning |
| --- | --- |
| `tests` | Number of test cases reported by the suite |
| `failures` | Failed assertions, typically with a `<failure>` element containing a stack trace |
| `errors` | Execution/initialization errors, typically with `<error>` |
| `skipped` | Test cases skipped per test provider status |
| `time` | Duration per report; not always directly comparable across machines |
| `testcase` | A single test case in the suite; has `name`, `classname`, and detail data |
| `system-out` / `system-err` | Console output if recorded/captured by the plugin; must be treated as potentially sensitive data |
| `properties` | Runtime/test properties if exported; do not assume safe for public disclosure |

For failures, the XML typically contains stack trace content inside `<failure>`/`<error>`. The HTML report turns this data into a readable interface, but **does not fix bugs** or generate new tests.

### 7.2. Distinguishing Fail and Skipped

A pipeline must understand:

- **Passed:** test case ran and succeeded.
- **Failure:** assertion failed.
- **Error:** execution/initialization error or unexpected exception.
- **Skipped:** test case did not run.
- **No test:** no test case detected; not synonymous with "all tests passed".

In CI, each category must be handled per policy. `failures=0` and `errors=0` are insufficient if `tests=0` or the test count drops abruptly.

## 8. Surefire Report Plugin: Building the HTML Page from XML

The plugin `org.apache.maven.plugins:maven-surefire-report-plugin` reads `TEST-*.xml` and produces a presentation report through Maven Reporting/Doxia.

Two important goals (plus Failsafe):

| Goal | Behavior |
| --- | --- |
| `surefire-report:report` | Generates HTML report; when run directly, may invoke the `test` lifecycle per goal description |
| `surefire-report:report-only` | Generates report from **existing** test results, **does not re-run tests** |
| `surefire-report:failsafe-report-only` | Generates report for Failsafe integration tests from matching output, does not re-run ITs |

For the requirement "run tests, then render HTML", the clear choice is **`report-only`**. This prevents site generation from silently running another pass of unit tests just to build the report.

### 8.1. ReportSet Rendering Only Existing Results

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-report-plugin</artifactId>
    <version>3.5.5</version>
    <reportSets>
        <reportSet>
            <reports>
                <report>report-only</report>
            </reports>
        </reportSet>
    </reportSets>
</plugin>
```

This is a **configuration snippet for `<reporting><plugins>`**, not the Surefire **test execution** plugin. When Site builds the report, it uses XML in the corresponding report directories.

**Trap:** `report-only` does not tell you whether the XML is fresh. After `mvn site`, if test results remain from an old commit, the page can still show `4 tests pass`. Therefore, you must run `clean verify` beforehand in the same job or have a mechanism to verify report provenance.

### 8.2. Where Is the Report Page Located?

When rendered in Maven Site, the page is typically at:

```text
target/site/surefire-report.html
```

This is the expected filename for the sample version config; if changing plugin versions or output report names, verify the actual `target/site` output. Do not confuse `target/site/surefire-report.html` with machine-readable data `target/surefire-reports/TEST-*.xml`.

### 8.3. `report-only` Differs from Running a Standalone Report

You can invoke a goal directly:

```bash
mvn -B org.apache.maven.plugins:maven-surefire-report-plugin:3.5.5:report-only
```

It does not run unit tests. **The output path when running a standalone goal** may not match the report path inside Site completely because the report goal configures `outputDirectory` based on how it is invoked. For the sample project, the main command to view the report page with full navigation remains `mvn -B site` after `verify`.

## 9. Three Output Formats and How to Choose a Consumption Channel

| Need | Suggested output | Consumer |
| --- | --- | --- |
| Read project overview | `target/site/summary.html` | Developer, reviewer, onboarding |
| View dependencies | `target/site/dependencies.html` | Maintainer, release reviewer |
| Copy Maven GAV for another project | `target/site/dependency-info.html` | Library consumer |
| View build plugins | `target/site/plugins.html` | Build maintainer |
| View test results in HTML | `target/site/surefire-report.html` | Developer and QA |
| Parse machine-readable test results | `target/surefire-reports/TEST-*.xml` | CI test reporter and scripts |
| Read detailed failure root cause | `target/surefire-reports/*.txt`, CI logs | Developer debugging |
| Inspect dependency tree | `dependency:tree` CLI output | Dev/CI/debug tool |
| Analyze unused/undeclared dependencies | `dependency:analyze` or `analyze-report` | Maintainer |
| Cross-check published artifact | `target/*.jar` and repository POM | Release pipeline |

**HTML is suited for human reading; XML is suited for machine aggregation; Maven exit code is suited as a build-blocking gate.** Do not use HTML as the sole source for release decisions.

## 10. Java 17 + Maven Project: Complete POM, Code, and Tests

The example project is named `site-report-lab`; it has one compile dependency so the Dependencies page is non-empty and JUnit Jupiter 5 to create two test suites totaling four cases.

Structure:

```text
site-report-lab/
├── pom.xml
├── src/
│   ├── main/java/demo/learning/site/
│   │   ├── GreetingService.java
│   │   └── Launcher.java
│   └── test/java/demo/learning/site/
│       ├── GreetingServiceTest.java
│       └── LauncherTest.java
└── tools/
    └── summarize-reports.py     (create if you want to parse XML with Python)
```

**Prerequisites:** JDK 17+, Maven 3.9.x, an environment permitted to access a Maven repository or prepared cache, and Python 3 only for the optional XML check step. Plugin/library versions are pinned for the hands-on exercise; **do not treat them as the latest versions** or guaranteed CVE-free at all times.

### 10.1. Complete POM

File `site-report-lab/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo.learning</groupId>
    <artifactId>site-report-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>
    <name>Site Report Lab</name>
    <description>A Java 17 learning project with Maven reports.</description>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.14.0</version>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.10.2</version>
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
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.5</version>
                <configuration>
                    <failIfNoTests>true</failIfNoTests>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-site-plugin</artifactId>
                <version>3.21.0</version>
            </plugin>
        </plugins>
    </build>

    <reporting>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-project-info-reports-plugin</artifactId>
                <version>3.9.0</version>
                <reportSets>
                    <reportSet>
                        <reports>
                            <report>summary</report>
                            <report>dependencies</report>
                            <report>dependency-info</report>
                            <report>plugins</report>
                        </reports>
                    </reportSet>
                </reportSets>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-report-plugin</artifactId>
                <version>3.5.5</version>
                <reportSets>
                    <reportSet>
                        <reports>
                            <report>report-only</report>
                        </reports>
                    </reportSet>
                </reportSets>
            </plugin>
        </plugins>
    </reporting>
</project>
```

**POM explanation:**

1. `packaging=jar` lets Maven use the default lifecycle to compile/test/package a standard JAR.
2. `commons-lang3` has the default `compile` scope, so the Dependencies page has a real production dependency.
3. `junit-jupiter` with `test` scope and Surefire 3.5.5 run JUnit Jupiter tests.
4. `maven.compiler.release=17` requires a JDK supporting Java release 17; it does not install a JDK.
5. `maven-site-plugin` is pinned in `build` to generate the website.
6. `maven-project-info-reports-plugin` is in `reporting` and selects only four report IDs.
7. `maven-surefire-report-plugin` in `reporting` selects `report-only` to build HTML from **already-generated** XML.
8. `failIfNoTests=true` forces this single module to fail when no tests are found, preventing a site showing "0 tests" while the build still turns green.
9. No fake SCM URL, developer email, or license is declared; the report only displays metadata the real POM contains.
10. There is no site deployment plugin; all outputs are created under `target/` and not published over the network.

### 10.2. `GreetingService.java`: Using an External Library

File `src/main/java/demo/learning/site/GreetingService.java`:

```java
package demo.learning.site;

import java.util.Locale;
import org.apache.commons.lang3.StringUtils;

public final class GreetingService {
    private GreetingService() {
    }

    public static String greet(String rawName) {
        String normalized = StringUtils.trimToEmpty(rawName)
                .toLowerCase(Locale.ROOT);
        if (normalized.isBlank()) {
            return "Xin chào, bạn!";
        }
        return "Xin chào, "
                + StringUtils.capitalize(normalized) + "!";
    }
}
```

The code uses a class from `commons-lang3` to trim and capitalize strings; thus, the compile dependency **is genuinely used**. Java 17 supports `String.isBlank()` and `Locale.ROOT`.

When passing `"  liNH  "`: trim → `"liNH"`, lowercase → `"linh"`, capitalize → `"Linh"`; the method returns `"Xin chào, Linh!"` verbatim.

### 10.3. `Launcher.java`: Entry Point to Observe Stdout

File `src/main/java/demo/learning/site/Launcher.java`:

```java
package demo.learning.site;

public final class Launcher {
    private Launcher() {
    }

    public static String message() {
        return GreetingService.greet("  liNH  ");
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
```

The project **does not configure `Main-Class` in the JAR manifest**, because the exercise focuses on Site/Reports. To run `Launcher`, pass `-cp` and the real dependency JAR if needed. Maven unit tests automatically provide the compile/test classpath, so manual `java -cp` configuration is not needed to run tests.

### 10.4. `GreetingServiceTest.java`: Three Test Cases

File `src/test/java/demo/learning/site/GreetingServiceTest.java`:

```java
package demo.learning.site;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class GreetingServiceTest {
    @Test
    void greetsNormalizedName() {
        assertEquals("Xin chào, Linh!",
                     GreetingService.greet("  liNH  "));
    }

    @Test
    void usesDefaultForBlank() {
        assertEquals("Xin chào, bạn!",
                     GreetingService.greet("  "));
        assertEquals("Xin chào, bạn!",
                     GreetingService.greet(null));
    }

    @Test
    void preservesUnicode() {
        assertEquals("Xin chào, Ánh!",
                     GreetingService.greet("  ÁNH  "));
    }
}
```

The tests both demonstrate logic and provide Surefire reports with clear test names. The second test contains two assertions but is still **one JUnit test case**; the number of methods annotated with `@Test` determines the typical test count in this example.

### 10.5. `LauncherTest.java`: Fourth Test Case

File `src/test/java/demo/learning/site/LauncherTest.java`:

```java
package demo.learning.site;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class LauncherTest {
    @Test
    void exposesExpectedMessage() {
        assertEquals("Xin chào, Linh!", Launcher.message());
    }
}
```

There are four `@Test` methods across **two test classes**. With Maven/Surefire configured in the sample POM, the expected result is:

```text
GreetingServiceTest: 3 tests
LauncherTest:        1 test
---------------------------
Total:               4 tests
Failures:            0
Errors:              0
Skipped:             0
```

These numbers are only **expected QA**; this Knowledge lesson does not claim to have run an actual Maven build in the user's workspace.

## 11. Practice: Run Tests First, Build Reports Afterward

From the project root directory:

```bash
mvn -version
mvn -B clean verify
```

Inspect the logs:

- Did the compiler plugin compile Java 17?
- Did the Surefire plugin detect `GreetingServiceTest` and `LauncherTest`?
- Were **4 tests run**, with failures/errors/skipped = 0?
- Did Maven report `BUILD SUCCESS`?
- Does `target/site-report-lab-1.0.0.jar` exist?

Afterward:

```bash
mvn -B site
```

Check the key files:

```text
target/site/index.html
target/site/summary.html
target/site/dependencies.html
target/site/dependency-info.html
target/site/plugins.html
target/site/surefire-report.html
```

These are the expected filenames of **the declared reports**, without guaranteeing that the site only has these six files. Site Plugin usually generates additional CSS, images, JavaScript, metadata, and navigation.

**Important:** open HTML in a browser only after `mvn site` has succeeded; if a page is missing, check the logs of the specific report plugin rather than assuming all report plugins use the same output name.

### 11.1. Extracting Key Information from Each Page

In `summary.html`, expect to see the project identifiers:

```text
GroupId:    demo.learning
ArtifactId: site-report-lab
Version:    1.0.0
Type:       jar
```

These are **values to verify**, not fixed HTML/display text strings. Skins/localization may change labels.

In `dependencies.html`, verify that `org.apache.commons:commons-lang3:3.14.0` appears with `compile` scope and `org.junit.jupiter:junit-jupiter:5.10.2` with `test` scope, along with transitive dependencies that may appear based on Maven resolution.

In `dependency-info.html`, look for the Maven coordinates snippet `demo.learning:site-report-lab:1.0.0` for consumers to reference this project. It **differs** from the list of dependencies declared by the project.

In `plugins.html`, inspect the build plugins present in the effective POM, such as compiler/surefire/site, with their corresponding versions. Do not treat the Plugins Report as definitive proof that all goals ran; it describes configuration/plugin metadata.

In `surefire-report.html`, expect to see **4 tests pass** split across two classes. The page may list actual durations that vary between runs; do not hardcode a fixed millisecond value into grading criteria.

### 11.2. Check Source Test XML Before Trusting the HTML Page

```text
target/surefire-reports/TEST-demo.learning.site.GreetingServiceTest.xml
target/surefire-reports/TEST-demo.learning.site.LauncherTest.xml
```

Open the XML or use the program in section 12. If these two XML files do not exist, the HTML report may be empty or show unexpected data; fix the `test` step/test discovery before adjusting Maven Site styling.

## 12. Automated XML Verification with Python 3

XML data is suitable for CI to aggregate test, failure, error, and skipped counts. To conveniently compare against HTML, create the **optional file** `tools/summarize-reports.py`:

```python
from pathlib import Path
from xml.etree import ElementTree as ET

report_dir = Path("target/surefire-reports")
files = sorted(report_dir.glob("TEST-*.xml"))

if not files:
    raise SystemExit("ERROR: no Surefire TEST-*.xml files found")

totals = {
    "tests": 0,
    "failures": 0,
    "errors": 0,
    "skipped": 0,
}

for path in files:
    root = ET.parse(path).getroot()
    if root.tag != "testsuite":
        raise SystemExit(f"ERROR: unexpected root tag in {path}")
    for attribute in totals:
        totals[attribute] += int(root.attrib.get(attribute, "0"))

print(f"Suite XML: {len(files)}")
print(f"Tests: {totals['tests']}")
print(f"Failures: {totals['failures']}")
print(f"Errors: {totals['errors']}")
print(f"Skipped: {totals['skipped']}")

if totals["tests"] != 4 or any(
    totals[name] != 0
    for name in ("failures", "errors", "skipped")
):
    raise SystemExit("ERROR: test summary did not meet expected policy")
```

From the project root, after `mvn -B clean verify`:

```bash
python3 tools/summarize-reports.py
```

On Windows environments with the Python launcher, you can substitute:

```powershell
py -3 tools\summarize-reports.py
```

With the exact two suites and four test cases of the sample project, expected stdout is:

```text
Suite XML: 2
Tests: 4
Failures: 0
Errors: 0
Skipped: 0
```

The script exits nonzero if no XML is found, the XML root is wrong, test count mismatches, or failures/errors/skipped violate policy. It is a **supplementary QA tool**, not a Maven test provider. If a project has nested XML suites, test namespacing, a custom Surefire provider/report schema, or another plugin generating test output, adjust the parser accordingly rather than using this script as a universal XML reader.

### 12.1. Why Is Verifying the Test Count Important?

A team with 200 tests that accidentally changes Surefire includes so only 1 test runs could still see `0 failures`. The example script requires exactly **4** because the sample project has four tests. In real projects, set a minimum count policy or check selected test suites per specification, and review whenever test counts drop without reason.

### 12.2. Do Not Parse Untrusted XML with Weak Settings

Python's `xml.etree.ElementTree` is normally suitable for reading test results generated by a trusted toolchain in CI. If you must process arbitrary externally supplied XML, consider an XML security policy, parser hardening, and size limits; do not turn a simple reporting script into an untrusted data parser without considering security.

### 12.3. Report XML Can Contain Sensitive Information

Do not publicly upload all XML/TXT files if tests print tokens, internal hostnames, paths containing personal info, or environment variables. `system-out`/`system-err`/stack trace data can leak secrets. Use CI artifact access controls and log redaction, and configure tests not to print sensitive data.

## 13. Running the Main Class with a Classpath Containing Dependencies

A default Maven JAR **does not bundle Commons Lang**. If you only run:

```bash
java -cp target/classes demo.learning.site.Launcher
```

the runtime may fail to find `org.apache.commons.lang3.StringUtils` without the dependency JAR on the classpath. When tests run, Maven/Surefire automatically builds the test classpath containing Commons Lang and JUnit, whereas the CLI Java launcher does not read `pom.xml`.

An easy way to verify is to have **Maven Dependency Plugin** write the runtime classpath to a file:

```bash
mvn -B org.apache.maven.plugins:maven-dependency-plugin:3.6.1:build-classpath -Dmdep.outputFile=target/runtime-classpath.txt -Dmdep.includeScope=runtime
```

The `build-classpath` goal has parameters depending on plugin version; inspect the generated file before using it. `target/runtime-classpath.txt` contains an OS-specific path string to the resolved dependency JARs.

To run reliably across platforms without concatenating wrong separators, a simple option is using a pinned **Maven Exec Plugin** with `exec.classpathScope` for CLI (e.g. `org.codehaus.mojo:exec-maven-plugin`), though in this lesson **running `main` is not required** to inspect Site/Reports. If running manually, choose the classpath separator matching the OS:

On Linux/macOS (substitute actual version/JAR path):

```bash
java -cp "target/classes:$HOME/.m2/repository/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.jar" demo.learning.site.Launcher
```

On Windows PowerShell (substitute `localRepository` path if configured differently):

```powershell
java -cp "target\classes;$env:USERPROFILE\.m2\repository\org\apache\commons\commons-lang3\3.14.0\commons-lang3-3.14.0.jar" demo.learning.site.Launcher
```

With the right classpath, the exact stdout of the Java command alone is:

```text
Xin chào, Linh!
```

The path construction in the example assumes the default Maven local repository. If settings changed `localRepository`, do not copy the command verbatim without checking the path. To create a real **executable distribution**, design a proper manifest/classpath or packaging plugin; this lesson focuses on build reports.

## 14. Inspecting Dependencies via Both Report and CLI

In the sample project, the two direct dependencies are Commons Lang (compile) and JUnit Jupiter (test). The Site Dependencies page explains the graph visually; for deeper investigation, run:

```bash
mvn -B org.apache.maven.plugins:maven-dependency-plugin:3.6.1:tree
```

Depending on version, output resembles:

```text
demo.learning:site-report-lab:jar:1.0.0
+- org.apache.commons:commons-lang3:jar:3.14.0:compile
\- org.junit.jupiter:junit-jupiter:jar:5.10.2:test
   ... other transitive artifacts ...
```

This is a **condensed diagram**, not verbatim stdout with exact line-drawing counts, and JUnit may pull in Jupiter API/Engine/Platform. **Do not hardcode** the entire transitive tree without resolving it on an actual machine.

### 14.1. Project Dependencies and License Metadata

The Project Info Dependencies page can display license metadata declared by dependency POMs. When investigating licenses, distinguish:

- The license field in a dependency's POM.
- The license of the actual source/binary for that artifact version.
- Transitive dependencies that carry their own licenses.
- Organizational policy and notice/copyleft obligations.
- CVEs/security advisories, which are not included in default Site report conclusions.

A project with a clean Dependencies page **has not been scanned for vulnerabilities**. An SBOM/SCA scanner is required if release policy demands it, independently of site rendering.

### 14.2. `dependency-info` Is a Snippet for Consumers

The `dependency-info` page typically shows an example:

```xml
<dependency>
    <groupId>demo.learning</groupId>
    <artifactId>site-report-lab</artifactId>
    <version>1.0.0</version>
</dependency>
```

That **does not prove** the artifact has been `deploy`ed to a repository the consumer can access. It is only the right coordinates to declare; consumers also need the actual artifact/POM installed/deployed and valid permissions/resolution.

## 15. Distinguishing Surefire Unit Tests from Failsafe Integration Tests

Maven Surefire Plugin is typically for **unit tests** bound to the `test` phase. Maven Failsafe Plugin is for integration tests, typically with goals `integration-test` and `verify`. The two have different output locations:

```text
target/surefire-reports/         unit tests
target/failsafe-reports/         integration tests
```

If a project only uses Surefire as in the example, do not expect a Failsafe HTML report automatically. If a real project uses Failsafe, you can add `maven-surefire-report-plugin` goal `failsafe-report-only` to `<reporting>` or generate it separately per plugin capabilities. **You must actually run `integration-test`/`verify` before rendering HTML**, because the `report-only` goal does not execute ITs.

### 15.1. Why Not Use `surefire-report` to Conclude Integration Tests Passed?

The plugin name "Surefire Report" is easily misunderstood. It can also render Failsafe reports via a dedicated goal, yet unit test data and integration test data **are not the same**. Unit tests may pass while container/database integration environments fail, or ITs were never triggered.

In CI, store separately:

- Surefire TEST XML + HTML for unit tests.
- Failsafe XML + HTML for ITs when present.
- Maven `verify` exit code, logs, and artifacts.
- Test environment (JDK, database/container versions) and test fixture state.

**Do not double-count test cases** from Surefire and Failsafe if the same test class is configured to run in both plugins.

## 16. Multi-Module Site: Parent, Module Links, and Report Outputs

Reactor example:

```text
learning-parent/
├── pom.xml             packaging=pom
├── model/pom.xml       packaging=jar
├── core/pom.xml        packaging=jar
└── cli/pom.xml         packaging=jar
```

When run from the root:

```bash
mvn -B clean verify
mvn -B site
```

Maven can generate **a site for each Maven project**, for example:

```text
target/site/
model/target/site/
core/target/site/
cli/target/site/
```

The root site can include a Modules report when Project Info Reports Plugin is configured properly. Child modules have their own dependencies/tests; **do not look only at root `target/site/surefire-report.html` and conclude every module has the same unit test count**.

### 16.1. Inheritance and Aggregation Differ

- `<modules>` groups modules into the Reactor.
- `<parent>` lets a child inherit `reporting`, plugin versions, and configuration when not overridden.
- `<dependencies>` expresses the Java artifact graph and affects dependency resolution.

A root aggregator containing `model`, `core`, and `cli` where children use a different parent **does not automatically inherit** the reporting section merely by being listed in `<modules>`.

### 16.2. Local Links and `site:stage`

Maven Site Plugin documentation warns that links between parent/child sites may not work when opening each `target/site` directly because **local directory layout differs from deployed layout**. When testing multi-module navigation, use `site:stage` per Maven plugin guidance, after configuring the required site URL/`distributionManagement`.

`site:stage` creates a local staging/mock copy to test links against the deployed site layout; **it does not automatically deploy**. Conversely, `site:deploy` can publish to a server once credentials/URL are configured. Do not use `site:deploy` merely to verify whether the site rendered enough HTML.

### 16.3. Where to Place Reports in a Parent POM

If you want all children to have the same reports:

```xml
<reporting>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-project-info-reports-plugin</artifactId>
            <version>3.9.0</version>
            <reportSets>
                <reportSet>
                    <reports>
                        <report>summary</report>
                        <report>dependencies</report>
                    </reports>
                </reportSet>
            </reportSets>
        </plugin>
    </plugins>
</reporting>
```

Put this section into the **parent that children actually inherit from**. Modules with `packaging=pom` and no tests may need a separate reporting policy for Surefire. Inspect each module's effective POM because a child can override reporting or active profiles.

## 17. Metadata Quality: Project Info Must Be Declared Intentionally

Project Info Reports reflect POM metadata. A project may add fields such as:

```xml
<name>Example Service</name>
<description>A JVM component maintained by the team.</description>
<url>https://example.org/documentation</url>

<licenses>
    <license>
        <name>Apache License, Version 2.0</name>
        <url>https://www.apache.org/licenses/LICENSE-2.0.txt</url>
    </license>
</licenses>
```

The snippet above **only illustrates syntax**. Do not copy `example.org` or declare an Apache-2.0 license for real production code if the project does not actually have that URL/license. Project info reports can show missing or wrong data if the POM is filled with unmanaged placeholders.

Other metadata groups may include:

- `<scm>`: source control URL and `connection`/`developerConnection`.
- `<developers>` / `<contributors>`: maintainers; fill only information approved for public disclosure.
- `<issueManagement>`: issue tracker.
- `<ciManagement>`: CI system and URL.
- `<distributionManagement>`: artifact repository and site deployment.
- `<organization>`, `<mailingLists>`, `<licenses>`: depending on project governance.

Do not put personal emails, internal URLs, tokens, or repository credentials into site reports published publicly. Even if the site is internal documentation, still apply access control and information review processes.

## 18. Doxia Source Content and Site-Generated Reports

Maven Site does not consist only of auto-generated reports. You can add manually written documentation in formats supported by Doxia/Maven Site, such as files in `src/site`. However, those are **authored guides**, whereas Project Info/Surefire reports are **plugin-generated data**.

The goal of this lesson is to produce reports updated from the POM and test execution, so `src/site/site.xml` or a large documentation tree is not required. Custom files can be added after the basic reports work properly.

**Do not confuse:** creating only `src/site/markdown/index.md` (if using a supported format) does not prove Surefire XML exists. And configuring `<reporting>` alone does not automatically create a detailed architecture README without source documentation.

### 18.1. `site.xml` Is Presentation/Navigation Configuration

The `src/site/site.xml` file can control menus, skin, logos, and links per the Maven Site Descriptor schema. This is navigation configuration, not a place to put Maven dependencies or test cases.

You do not need to add `site.xml` just to view the four Project Info reports and one Surefire report. When custom navigation is needed, create a valid file for the Site Plugin version in use and inspect rendered HTML/relative links.

## 19. CI Pipeline: Run Tests First, Then Publish HTML

A suitable sequence for a Java project:

```text
Checkout source commit
        │
        ▼
Select approved JDK/Maven/Wrapper from config
        │
        ▼
mvn -B clean verify
        │
        ├─ Maven exit code
        ├─ Surefire TEST-*.xml + *.txt
        └─ target/*.jar
        │
        ▼
Verify suite count, failures/errors/skipped
        │
        ▼
mvn -B site
        │
        ├─ target/site/summary.html
        ├─ target/site/dependencies.html
        ├─ target/site/plugins.html
        └─ target/site/surefire-report.html
        │
        ▼
Archive CI test report XML (machine-readable)
Archive Maven Site HTML (human-readable, proper permissions)
        │
        ▼
Promote/publish artifacts only when QA gates pass
```

Maven can run `verify` then `site` in one command, but **CI should usually separate the steps** to clearly report whether build/test failed or report rendering failed, and still save test XML when Maven `verify` fails.

### 19.1. Do Not Upload Only the Website and Discard Surefire XML

Many CI systems provide test trend views, failed test lists, and per-suite history based on JUnit-format XML. HTML sites are hard to aggregate across thousands of builds and may contain resource links. Therefore, keep **two distinct artifact classes**:

- **Machine-readable:** XML in `target/surefire-reports/`, including relevant logs if policy allows.
- **Human-readable:** the entire `target/site/` directory, not just `index.html`, because other HTML files need CSS/images.

Do not use `target/site` as the sole parsing source to determine failure counts. Also do not publicly expose files containing stack traces/paths/secret values.

### 19.2. Running `site` When `verify` Fails?

If `mvn verify` fails due to unit tests, by default the pipeline may stop before Site. For debugging, you can still upload **Surefire XML and logs** in CI's cleanup/`finally` step. You may render a supplementary report from the written XML using `report-only` if the workflow permits, but you must never turn successful report rendering into job success when tests fail.

Do not try to re-run `surefire-report:report` which may fork `test` and overwrite/alter the original evidence. When investigating failures, keep the logs/reports of the failed run and their corresponding timestamps.

### 19.3. Artifact Version and Provenance

The site bundle should be tied to the commit, Maven version, JDK, POM, and dependency versions used during generation. Because Project Info Reports read the project model, an HTML site uploaded after source modifications without refreshed test XML can tell two conflicting stories.

For auditing, save from the same run:

- Source commit hash and branch/tag per workflow.
- Maven/JDK/toolchain versions.
- `mvn verify` exit status.
- XML test reports, Site HTML, JAR/WAR, and POM.
- File hashes of the artifact/report bundle when required.
- Active profiles and dependency lock/policies if the project has them.

## 20. Systematically Verifying Site Output

After the two steps:

```bash
mvn -B clean verify
mvn -B site
```

check these conditions:

| Condition | How to verify | Demo expectation |
| --- | --- | --- |
| Test execution | Surefire XML + Maven logs | 4 test cases |
| No test errors | XML failures/errors | 0/0 |
| None skipped | XML skipped | 0 |
| Total suites | List of `TEST-*.xml` | 2 |
| Site exists | `target/site/index.html` | Present |
| Project info | `summary.html` | Has demo GAV |
| Dependencies | `dependencies.html` | Has Commons Lang/JUnit |
| Consumer coordinates | `dependency-info.html` | Has `demo.learning:site-report-lab:1.0.0` |
| Plugin report | `plugins.html` | Has build plugins |
| HTML test results | `surefire-report.html` | Shows 4 tests pass |
| Main artifact | `target/site-report-lab-1.0.0.jar` | Present |
| Security/provenance | Data/report review and CI policy | No secret leaks |

These are the **acceptance criteria** of the example. Maven is not run inside this Knowledge lesson, so we do not claim to have observed these files on a specific machine.

### 20.1. Checking One HTML File Does Not Guarantee a Usable Website

If you copy only `index.html` without CSS/JS/images or linked pages, the site may lose styling, have broken links, or miss content. When saving artifacts, archive **the entire `target/site` directory**, but only after reviewing for sensitive information.

If multi-module, also collect child sites or a staged site according to distribution policy. Do not assume root `target/site` contains all HTML/test data of every child.

### 20.2. Checking Timestamps and Stale Files

`mvn clean` deletes the project's `target` via Clean Plugin, helping reduce the risk of stale HTML/XML. In multi-module or CI setups with workspace caching, ensure cleanup covers the right set of modules. If you only run `-pl :one-module clean verify site` yet archive `**/target/site` across the entire repository, you may pick up stale sites from unselected modules.

A simple rule: uploaded artifacts/reports must have a clear relationship to **modules built in the current run**, rather than taking any file existing on disk as proof.

## 21. Common Errors When Generating Maven Site and Reports

| Symptom | Possible cause | How to isolate |
| --- | --- | --- |
| No `target/site/index.html` | `mvn site` not run or plugin failed | Check site plugin log, version, network/repository |
| Site exists, but Dependencies missing | Project Info Reports/`reportSet` unconfigured or report goal failed | Check `<reporting>`, plugin version, and Site log |
| `summary.html` lacks metadata | POM lacks name/description/SCM/team | Add **real** info, do not invent |
| `dependency-info` only has GAV | That is a snippet report for consumers, not a dependency tree | Check `dependencies.html` or `dependency:tree` |
| Dependencies page does not show expected artifact | Different scope/profile/management or resolution failed | Check effective POM and dependency tree |
| `target/site/surefire-report.html` missing | Surefire Report Plugin unconfigured or report goal failed | Read Site logs and `reportSets` |
| Surefire report HTML is empty | Missing `TEST-*.xml`, tests skipped, or different report path | Run `mvn clean verify` then inspect XML |
| HTML tests show PASS, but new code untested | Stale XML from old build | Clean workspace and tie report to current commit |
| `mvn site` succeeds, but unit tests failed earlier | Site does not replace test lifecycle | Use Maven `verify` exit code as gate |
| Test count = 0 without failing | Surefire did not discover tests or skip flags | Check test class naming, provider, `failIfNoTests` |
| XML exists, but no HTML site | Site not run or Surefire Report config missing | Run `site` with pinned reporting plugin |
| `report-only` does not generate new XML | Goal only renders existing data | Run `test` phase beforehand |
| `surefire-report:report` runs tests again | Goal may invoke `test` phase | Use `report-only` if XML already exists |
| Maven project report is slow | Too many report plugins/SCM fetches/dependency resolutions | Select needed `reportSets`, inspect plugin logs |
| Site differs between local and CI | Different profiles, settings, Maven/JDK/plugin versions | Pin toolchain, record active profiles |
| Multi-module links break locally | Local site layout differs from deployed layout | Use `site:stage` per docs and site distribution config |
| Root report lacks child tests | Each module has its own site/Surefire output | Collect right module sites and XML |
| Site deploy fails | Missing `distributionManagement.site`/credentials | Distinguish site build from site deploy |
| Dependency analyze falsely reports unused | Bytecode analyzer misses reflection/runtime usage | Review code/config; do not blindly delete |
| License report lacks data | Dependency POM metadata missing or wrong | Use dedicated license compliance tools |
| Report shows dependency with CVE? | Site reports are not a security scanner | Add SCA/SBOM/security policy |
| XML contains credentials | Tests logged secrets/sensitive stack traces | Redact and restrict CI artifact permissions |
| Maven Site Plugin 4 fails on Maven 3 | Incompatible Maven core/plugin version | Choose plugin 3.x for Maven 3; check compatibility docs |
| Report CSS links missing on upload | Uploaded only one HTML instead of entire site | Archive `target/site` as a directory |
| Only test TXT exists, no XML | Different Surefire config or test provider/output path | Check XML report configuration and logs |
| Maven `verify` has integration tests, but Site only reports unit tests | Separate Failsafe report not configured | Collect `failsafe-reports` and corresponding `report-only` |

### 21.1. Effective Debugging Order

1. Check `mvn -version`: which Maven/JDK is running?
2. Check `pom.xml` and effective POM: are reporting plugins/versions/`reportSets` right?
3. Run `mvn -B clean verify`: did Surefire run and create fresh `TEST-*.xml`?
4. Open XML: what are test counts/failures/errors/skipped?
5. Run `mvn -B site`: which plugin reports an error?
6. Check generated HTML files and relative links.
7. Compare the Dependencies page against `dependency:tree` in the same environment.
8. If multi-module, inspect each module's site and staging layout.
9. Check CI artifact upload path, permissions, and freshness.
10. If preparing a release, check security/provenance, not just a pretty UI report.

Do not try to fix an undiscovered test suite by editing HTML menus. The issue must be resolved at the **lifecycle/test provider** level first.

## 22. Site Plugin 3.x and Maven 4: Compatibility Notes

Maven Site Plugin has different version lines. For **Maven 3**, use a compatible Maven Site Plugin 3.x line; for example, pin `3.21.0`. Changes in Doxia, Maven Reporting API, and Maven Site Plugin 4.x may require a different Maven runtime.

When changing toolchains, check:

- Maven version, JDK version, and minimum requirements of Site Plugin.
- Does the Project Info Reports Plugin version work with the Site Plugin in use?
- Can the Surefire Report Plugin version render Surefire XML produced by the test plugin version?
- Have any Report IDs changed or been deprecated? `dependency-info`, for example, has a rename path in Project Info Reports docs.
- Does site skin/Doxia configuration alter navigation/report links?
- If multi-module, does the site staging/deploy layout differ?

**Do not carry a Maven 3 configuration over to Maven 4 without verification**. A Site report can fail due to incompatible build tool/reporting APIs even when Java code still compiles.

## 23. Optimizing Report Selection by Audience

### 23.1. New Team Members (Onboarding)

Include pages:

- Summary: GAV, name/description, where to find sources.
- Dependencies: libraries, scopes, and dependency tree.
- Plugins: understand how Java/tests/site are built.
- Surefire Report: see which parts are tested.
- A README or authored architecture doc if business context is needed.

Enabling every report goal is not required for an onboarding Site.

### 23.2. Dependency Maintainers

Need the Dependencies page and CLI dependency tree, plus `dependencyManagement`/convergence when relevant, cross-checked with the effective POM, version mediation, security scanners, and module-specific dependencies.

An `unused declared` report does not automatically mean "can be deleted immediately". Libraries used via reflection, annotation processors, or class loading may not be detected by the static analyzer.

### 23.3. QA/CI Engineers

Need raw Surefire XML, Failsafe XML if present, Maven exit code, test count trends, failures/skipped, JDK/versions, and HTML only as a reading interface.

A Site showing `4 tests pass` is a snapshot of **one specific build**, not proof of sufficient regression coverage or the latest tests if provenance is unclear.

### 23.4. Release/Compliance Reviewers

Need artifact metadata, the published POM, dependency graph, separate license/security audits, checksums, and report access control. Maven Site is supporting documentation, not a replacement for signing tools, SCA, or approval policies.

## 24. Self-Check Questions

**Question 1.** Does `mvn site` guarantee that fresh unit tests were run?

**Answer:** No. You must run `test`/`verify` explicitly and ensure reports only read XML from the current run. `report-only` does not execute tests.

**Question 2.** How do `project-info-reports:dependency-info` and `project-info-reports:dependencies` differ?

**Answer:** `dependency-info` displays Maven coordinate snippets for consumers to declare this project; the `dependencies` report lists and describes libraries that the project depends on.

**Question 3.** Where is Surefire `TEST-*.xml` located by default in a single-module project?

**Answer:** Usually in `target/surefire-reports/`, not `target/site/`.

**Question 4.** Does `report-only` showing 4 tests pass prove 4 tests just ran on this commit?

**Answer:** No. The XML could be an old file. You need `clean verify` and to tie test reports to the current CI run/commit.

**Question 5.** In the sample POM, a test class has three `@Test` methods with four assertions. How many tests does Surefire count for this class?

**Answer:** Three test cases under normal JUnit 5 behavior, because test case count does not equal assertion count.

**Question 6.** Does a Project Dependencies page listing license `Apache-2.0` sufficiently prove the dependency has no CVEs?

**Answer:** No. License metadata is not vulnerability analysis; dedicated security tools/policies are required.

**Question 7.** Is `mvn site:deploy` suitable solely for inspecting local HTML?

**Answer:** No. It may require `distributionManagement` and publishing permissions; use `mvn site` to build locally and inspect `target/site`.

## 25. Checklist Before Handing Over Maven Site and Test Reports

- [ ] Project POM has GAV, name/description, and required metadata, without fabricated placeholder URLs/emails?
- [ ] Maven Site Plugin version is compatible with the Maven/JDK in use?
- [ ] `<reporting>` has the proper Project Info Reports Plugin and required `reportSets`?
- [ ] Surefire Plugin runs unit tests in the `test` phase and generates `TEST-*.xml`?
- [ ] Surefire Report Plugin in `reporting` uses `report-only` when avoiding re-running tests?
- [ ] `mvn -B clean verify` runs on the right source commit without skipping?
- [ ] Test counts, failures, errors, and skipped counts are verified against fresh XML?
- [ ] `mvn -B site` creates `target/site/index.html` and declared HTML pages?
- [ ] Summary page has correct GAV, and Dependencies contains the right direct/transitive graph?
- [ ] `dependency-info` consumer snippet is distinguished from the dependency tree?
- [ ] Report HTML and XML come from the same build/version, with no stale reports?
- [ ] If multi-module, child reports are collected and staged links are verified?
- [ ] If Failsafe ITs exist, separate integration test reports are generated/verified?
- [ ] License/security safety is not concluded solely from Dependencies/licenses metadata?
- [ ] CI archives XML and logs even when `verify` fails, without turning a passing site render into a test pass?
- [ ] HTML reports are archived with assets under appropriate access control?
- [ ] Test output does not leak tokens, personal data, or sensitive internal content?
- [ ] Commit, JDK/Maven versions, and artifact provenance are recorded to reproduce reports?
- [ ] Prior to publishing a public site or release artifact, proper review and policy checks passed?

**Conclusion:** Maven Site connects **project info**, **dependency reports**, and **unit test results** into a readable HTML website. Project Info Reports describe the POM/GAV/graph; Surefire creates test XML; Surefire Report displays that XML as HTML. A reliable workflow is **run `clean verify` on current sources → inspect Surefire XML and exit code → run `site` → cross-check each HTML page → archive report artifacts with clear provenance**. Do not equate "site generated" with "tests passed" or "dependencies are safe"; those conclusions require separate evidence and tooling.

### Official Documentation

- [Apache Maven Site Plugin — Usage](https://maven.apache.org/plugins/maven-site-plugin/usage.html)
- [Apache Maven Site Plugin 3.21.0 — Plugin Info](https://maven.apache.org/plugins-archives/maven-site-plugin-3.21.0/plugin-info.html)
- [Apache Maven Project Info Reports Plugin — Plugin Info](https://maven.apache.org/plugins/maven-project-info-reports-plugin/plugin-info.html)
- [Project Info Reports — Run Selective Reports](https://maven.apache.org/plugins/maven-project-info-reports-plugin/examples/selective-reports.html)
- [Project Info Reports — Dependencies Goal](https://maven.apache.org/plugins/maven-project-info-reports-plugin/dependencies-mojo.html)
- [Project Info Reports — Dependency Info Goal](https://maven.apache.org/plugins/maven-project-info-reports-plugin/dependency-info-mojo.html)
- [Maven Surefire Plugin — Usage](https://maven.apache.org/surefire/maven-surefire-plugin/usage.html)
- [Maven Surefire Report Plugin — Usage](https://maven.apache.org/surefire/maven-surefire-report-plugin/usage.html)
- [Maven Surefire Report — report-only Goal](https://maven.apache.org/surefire-archives/surefire-3.5.5/maven-surefire-report-plugin/report-only-mojo.html)
- [Maven Dependency Plugin — Usage](https://maven.apache.org/plugins/maven-dependency-plugin/usage.html)
- [Apache Maven — Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
