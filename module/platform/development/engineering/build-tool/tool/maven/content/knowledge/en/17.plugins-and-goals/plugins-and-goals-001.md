# Maven Build Plugins, Reporting Plugins, and Their Responsibilities

## 1. The Big Picture: Maven Works Through Plugins

A Java project requires many different operations: copying resources, compiling source code, running unit tests, packaging JARs, checking quality, and generating documentation for readers. **Maven core** manages the Project Object Model (POM), the build lifecycle, and how tasks are executed; most of the concrete work is provided by **Maven plugins**.

Two functional groups you will commonly encounter are:

- **Build plugins**: execute work during building, testing, packaging, installing, or releasing artifacts; declared/configured primarily under `<build><plugins>` or managed under `<build><pluginManagement>`.
- **Reporting plugins**: generate reports, documentation, or informational pages to integrate into the **Maven Site**; declared/configured primarily under `<reporting><plugins>`. Typically, they run when Maven executes the **site lifecycle**.

What is easy to confuse is that **a single plugin artifact can provide both build goals and report goals**. For example, the Maven Javadoc Plugin can generate Javadoc standalone and also participate in the site reporting system. Therefore, you must look at **the goal, where it is configured, and how it is invoked**, rather than applying a rigid label to every plugin.

### Opening Scenario

You run:

~~~bash
mvn clean verify
~~~

and see that the project has `target/classes`, `target/*.jar`, and `target/surefire-reports/`. However, `target/site/index.html` or the Javadoc report on the site has not appeared. You add the Maven Javadoc Plugin to `<reporting>` and run `mvn verify` again, yet the site still does not appear.

This is **normal**: `verify` is a phase of the **default lifecycle**, whereas `site` belongs to the **site lifecycle**. Declaring a reporting plugin does not automatically bind it to `verify`. You typically need:

~~~bash
mvn clean verify
mvn site
~~~

or to invoke the phases sequentially in the same command:

~~~bash
mvn clean verify site
~~~

Provided the POM and plugins are configured appropriately, the first command produces build/test outputs; the second uses the appropriate data to build the report pages. Running `site` **is not** a substitute for test/build verification.

### Learning Objectives

After this lesson, you will be able to:

1. Explain how plugin, goal, Mojo, lifecycle, phase, and execution differ.
2. Distinguish between `<build>`, `<reporting>`, `<pluginManagement>`, and `<reportSets>`.
3. Identify the responsibilities of the Compiler, Resources, Surefire, Failsafe, JAR, Site, Javadoc, Project Info Reports, and Surefire Report plugins.
4. Explain why `mvn verify` and `mvn site` produce **two different kinds of outputs**.
5. Write a working Java 17 POM with build plugins, reporting plugins, unit tests, and HTML reports.
6. Choose the right way to invoke a goal directly or configure a goal in the lifecycle.
7. Understand that a reporting plugin **presents results** but is not necessarily the place that **generates/verifies the source data**.
8. Diagnose build/report errors, empty sites, missing test reports, confusing `site-deploy` with `deploy`, and multi-module issues.

## 2. Plugin, Goal, and Mojo: Three Concepts Not to Mix Up

Each Maven plugin is an artifact with coordinates such as:

~~~text
org.apache.maven.plugins:maven-compiler-plugin:3.14.0
~~~

A plugin can provide multiple **goals**, for example:

~~~text
compiler:compile
compiler:testCompile
~~~

A goal is an invocable Maven task. The Java implementation side of a goal is commonly called a **Mojo** (Maven plain Old Java Object): a class describing parameters, behavior, and, when applicable, a default phase.

You can visualize it as:

~~~text
POM + Maven Core
       |
       v
Plugin artifact
       |
       +-- goal A  -> one task
       +-- goal B  -> one task
       +-- goal C  -> one task
       |
       v
Goal invoked directly or bound to a lifecycle phase
       |
       v
Output: bytecode / JAR / test results / report / site / ...
~~~

For example:

- `mvn compiler:compile` directly invokes one goal of the Compiler Plugin.
- `mvn compile` asks Maven to run the **default lifecycle up to the `compile` phase**. For a `packaging=jar` project, Maven has default bindings, typically including `resources:resources` and `compiler:compile` at their respective phases.
- `mvn site` asks Maven to run the **site lifecycle** up to the `site` phase; the Maven Site Plugin generates the site and invokes the appropriate report goals.
- `mvn javadoc:javadoc` directly invokes the Javadoc goal; this **does not mean** the entire site lifecycle has been executed.

**Key point:** a phase is not a goal, and a plugin is not a phase. A phase can have multiple goals, or no goals at all; a plugin can contribute multiple goals to different phases.

## 3. What Is a Build Plugin?

According to Apache Maven documentation, **build plugins** are configured in `<build>` and perform build work. Their goals can be:

1. Bound to the lifecycle by default packaging (for example, Compiler, Resources, Surefire, JAR for `jar` packaging).
2. Bound by you using `<executions><execution><phase>...`.
3. Invoked directly on the CLI using `plugin-prefix:goal` or full plugin coordinates.

### 3.1. Common Build Plugins

| Plugin | Typical goals/tasks | Commonly associated phase | Output or effect |
| --- | --- | --- | --- |
| Maven Resources Plugin | `resources:resources`, `resources:testResources` | `process-resources`, `process-test-resources` | Copies/filters resources into the output directory |
| Maven Compiler Plugin | `compiler:compile`, `compiler:testCompile` | `compile`, `test-compile` | `.class` files in `target/classes` and `target/test-classes` |
| Maven Surefire Plugin | `surefire:test` | `test` | Runs unit tests; XML/TXT in `target/surefire-reports` |
| Maven JAR Plugin | `jar:jar` | `package` for `jar` packaging | `target/<artifactId>-<version>.jar` under default configuration |
| Maven Failsafe Plugin | `failsafe:integration-test`, `failsafe:verify` | `integration-test` and `verify` when configured | Runs/evaluates integration tests; `target/failsafe-reports` |
| Maven Clean Plugin | `clean:clean` | `clean` of the clean lifecycle | Cleans old `target`/outputs as configured |
| Maven Install Plugin | `install:install` | `install` | Installs the artifact into the local Maven repository |
| Maven Deploy Plugin | `deploy:deploy` | `deploy` | Publishes the project artifact to a remote artifact repository |
| Maven Shade Plugin | `shade:shade` | Typically bound to `package` when used | Creates a shaded/uber JAR as configured |
| Maven Antrun Plugin | `antrun:run` | Phase bound by you | Runs appropriate Ant tasks |

**Not every plugin in the table runs automatically in every project.** Default bindings depend on `packaging` and the Maven core version; goals like Shade or Failsafe usually require execution configuration. Merely seeing a plugin in `<build><plugins>` does not prove an arbitrary goal has run.

### 3.2. Role of `<executions>`

Illustrative POM snippet (only a portion of `<project>`):

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-antrun-plugin</artifactId>
            <version>3.1.0</version>
            <executions>
                <execution>
                    <id>say-hello-during-validate</id>
                    <phase>validate</phase>
                    <goals>
                        <goal>run</goal>
                    </goals>
                    <configuration>
                        <target>
                            <echo message="BUILD GOAL EXECUTED"/>
                        </target>
                    </configuration>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
~~~

When running `mvn validate`, Maven reaches the `validate` phase and executes the bound Antrun goal. If you only place the plugin under `<plugins>` without a packaging-bound default goal, a valid default phase, or an execution, you cannot assume Antrun will run.

`<executions>` is the mechanism for **build plugin goals**. To select **report goals** generated in the site, you normally use `<reportSets>` in the reporting section, rather than placing `<execution><phase>site</phase>` for every report.

## 4. What Is a Reporting Plugin?

**Reporting plugins** generate report content for the **Maven Site**, for example:

- Project information: name, version, dependencies, developer team, SCM, license, build configuration.
- Javadoc API documentation of Java code.
- Unit test result reports from XML generated by Surefire.
- Style/analysis reports supported by Checkstyle, PMD, JXR, or corresponding inspection tools.

Report outputs are typically **HTML, CSS, JavaScript, or web resources** in `target/site` (by default), distinct from the packaged JAR file and the raw XML test reports.

### 4.1. Common Reporting Plugins

| Reporting plugin | Responsibility | Input data | Typical output |
| --- | --- | --- | --- |
| Maven Project Info Reports Plugin | Summary, Dependencies, Plugins, SCM, Licenses pages... | POM/effective model and required metadata | HTML project information pages |
| Maven Javadoc Plugin | Generates API documentation for classes/methods | Java source and Javadoc comments | `target/site/apidocs/index.html` |
| Maven Surefire Report Plugin | Renders test statistics and details | `target/surefire-reports/TEST-*.xml` | `target/site/surefire-report.html` |
| Maven JXR Plugin | Line-by-line Java source cross-reference | Java source | HTML xref; can be linked from other reports |
| Maven Checkstyle Plugin | Coding style rules report (if report goal configured) | Java source/ruleset | Style check HTML |
| Maven PMD Plugin | Source code issues and duplicate code report | Java source, rule set | Analysis/CPD HTML |
| Maven Site Plugin | Coordinates site generation and integrates reports | `src/site`, `<reporting>`, report goals | `target/site/index.html` and related files |

**Distinguish functional group from plugin name:** Maven Javadoc, Checkstyle, or PMD can support **both build goals and report goals**. Surefire Plugin specializes in running tests, while Surefire **Report** Plugin specializes in building HTML pages from test results. Maven Site Plugin coordinates building the site; it is itself usually versioned under `<build><plugins>` or `pluginManagement`.

### 4.2. A Report Goal Does Not Necessarily Generate Source Data

Some reports only read existing data:

~~~text
surefire:test
    |
    v
target/surefire-reports/TEST-*.xml
    |
    v
surefire-report:report-only (in site/reporting)
    |
    v
target/site/surefire-report.html
~~~

If XML test reports do not yet exist, the `report-only` goal **does not automatically run tests** to generate data. The report may be missing, empty, or state that there are no results. In that case, the right approach is to run `mvn test`/`mvn verify` first, not to randomly turn a reporting plugin into a build plugin.

Conversely, `surefire-report:report` (without "only") has behavior associated with running tests; you should not assume the two goals are identical. In the hands-on lab, we intentionally use **`report-only`** to separate **running tests** from **displaying test results**.

### 4.3. Build Failure and Report Error Display Are Two Different Issues

If a unit test fails during the `test` phase, the build normally receives `BUILD FAILURE` via Surefire. A site report can **display** a failing test result, but merely generating an HTML page is not the mechanism that guarantees the pipeline fails.

Conversely, a report plugin can encounter an error while rendering pages and cause `mvn site` to fail even though `mvn verify` previously PASSED. You must distinguish **build artifact failure** from **documentation publishing failure**.

## 5. Three Lifecycles: default, clean, and site

Maven has three built-in lifecycles: `default`, `clean`, and `site`. Each lifecycle has its own phases.

~~~text
clean lifecycle
  pre-clean -> clean -> post-clean
                  |
                  v
            clean old output

default lifecycle (abbreviated)
  validate -> compile -> test -> package -> verify -> install -> deploy
                |          |        |
                v          v        v
           target/classes  tests   target/*.jar
                                      |
                                      v
                            releasable artifact

site lifecycle
  pre-site -> site -> post-site -> site-deploy
                |
                v
            target/site/
              index.html
              summary.html
              dependencies.html
              apidocs/
              surefire-report.html
~~~

**This is an abbreviated diagram**, not including every phase between `compile` and `verify`; outputs only exist if the corresponding goal/configuration ran.

### 5.1. What Does Each Command Do?

| Command | Meaning | Do not infer |
| --- | --- | --- |
| `mvn clean` | Runs the clean lifecycle up to `clean` | Does not run `compile` or `site` |
| `mvn test` | Runs the default lifecycle up to `test` | Does not necessarily package a JAR or site |
| `mvn package` | Runs up to `package` | Does not automatically generate site HTML pages |
| `mvn verify` | Runs up to `verify`, including earlier default phases | Does not automatically invoke `site` just because `<reporting>` exists |
| `mvn site` | Runs the site lifecycle up to `site` | Is not `mvn verify` and does not guarantee tests ran |
| `mvn clean verify site` | Invokes lifecycles/phases sequentially on the CLI | Not equivalent to a single plugin goal |
| `mvn deploy` | Publishes the project artifact to an artifact repository | Not the same as `site-deploy` |
| `mvn site-deploy` | Publishes the generated site via Site Plugin when configured | Not used to publish binary JARs |

A Maven CLI invocation can include multiple phases from different lifecycles. `mvn clean verify site` is a clear way to first build/test the artifact, then build the site from the appropriate data. If the site needs a report source generated by a separate plugin, you still must configure the source goal in the right phase.

**Maven 4 note:** some phases/bindings and plugin compatibility have changed. The hands-on lab below pins **Maven 3.9.x, Java 17+** for consistent behavior, and checking compatibility before migrating to Maven 4 is recommended.

### 5.2. `site-deploy` Is Not `deploy`

`mvn deploy` pushes artifacts such as `jar` and `pom` to a **Maven artifact repository** according to `distributionManagement/repository` and artifact distribution requirements.

`mvn site-deploy` uses the **site lifecycle**, pushing **website/documentation files** to a site server or managed location according to `distributionManagement/site` over the appropriate protocol.

These are two different destinations, even when a project declares both under `distributionManagement`. Do not run `mvn site-deploy` expecting it to update a JAR on Nexus or Artifactory.

## 6. POM Configuration: build and reporting Have Separate Structures

### 6.1. Overall Structure

~~~xml
<project>
    <!-- Standard project fields -->

    <build>
        <pluginManagement>
            <plugins>
                <!-- Managed plugin versions and configuration -->
            </plugins>
        </pluginManagement>
        <plugins>
            <!-- Build plugins and executions -->
        </plugins>
    </build>

    <reporting>
        <excludeDefaults>false</excludeDefaults>
        <plugins>
            <!-- Report plugins and reportSets -->
        </plugins>
    </reporting>
</project>
~~~

This is an **XML outline**, not a complete buildable POM, as namespace/modelVersion and required elements are omitted.

**Roles of the four locations:**

- `build/plugins`: plugins used by the project for build goals and site orchestration if applicable.
- `build/pluginManagement`: version/configuration defaults for **build plugins** when used; does not automatically run every goal.
- `reporting/plugins`: plugins providing report goals for the site, where `configuration` and `reportSets` can be placed.
- `reporting/excludeDefaults`: when true, excludes default reports added by the Site Plugin (such as default Project Info reports), useful when you want the site to contain only selected reports.

### 6.2. Build `<executions>` and Reporting `<reportSets>` Are Different

Build execution:

~~~xml
<executions>
    <execution>
        <id>check-on-verify</id>
        <phase>verify</phase>
        <goals>
            <goal>check</goal>
        </goals>
    </execution>
</executions>
~~~

The snippet above makes sense **only if** the plugin being used actually has an appropriate goal named `check`, such as a quality-checking plugin. Do not copy that fragment into any plugin that does not support `check`.

Report set:

~~~xml
<reportSets>
    <reportSet>
        <reports>
            <report>summary</report>
            <report>dependencies</report>
        </reports>
    </reportSet>
</reportSets>
~~~

The snippet above selects report goals supported by the corresponding plugin, such as the Maven Project Info Reports Plugin. It **does not automatically bind the `summary` or `dependencies` goal to the `verify` phase**. When running `mvn site`, the Site Plugin uses the `reporting` configuration to coordinate the selected reports.

### 6.3. One Plugin Can Play Both Roles

Apache Maven guides state that **a plugin does not have to be permanently classified as only build or only report**. A plugin can have multiple Mojos, some of which are report goals suitable for the Maven Site.

For example, the Maven Javadoc Plugin:

- Declared under `<reporting>` so the Site Plugin generates Javadoc and links it into site navigation.
- Invoked via `javadoc:javadoc` directly to export Javadoc without requiring the entire Maven Site to be built.
- Can be configured under `<build>` and have an appropriate goal bound to a specific phase if the workflow genuinely needs it.

Therefore, you should not say "Javadoc is always a reporting plugin and cannot be invoked like a build plugin" or "a report cannot be run via the CLI." Read the plugin documentation and choose the usage that fits your goal.

## 7. Direct Configuration and `pluginManagement`

Suppose a parent POM standardizes the Java Compiler Plugin version `3.14.0` across multiple modules:

~~~xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.0</version>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
~~~

This is a **parent POM fragment**. `pluginManagement` manages versions and configurations that can apply to plugins used in modules; it **does not automatically generate an arbitrary goal execution**.

When a module declares this plugin in `<build><plugins>` or `jar` packaging has a compile binding needing the plugin, the managed version/configuration can apply. However, you cannot simply add `maven-shade-plugin` to `pluginManagement` and expect `shade:shade` to run automatically on `mvn package`.

For reporting plugins, **pin the version directly inside `<reporting><plugins>`**. Modern versions of the Maven Site Plugin can combine configuration from `<reporting>` and the build/pluginManagement section in appropriate contexts, but that is no reason to leave a reporting plugin's version unspecified when reproducible builds are needed.

### An Important Configuration Detail

According to the official Guide to Configuring Plug-ins:

- During **`mvn site`**, Maven Site Plugin version 3.4 and later can use configuration in `<reporting>` as well as relevant parameters in `<build>`.
- When you invoke **a report goal directly**, such as `mvn javadoc:javadoc`, configuration specifically under `<reporting>` **is not automatically used the way it is in site**; parameters under the plugin's build section and CLI parameters are the sources processed by direct goal invocation according to the corresponding mechanism.

Hence, two commands can output reports with different content/paths/filters, even with the same plugin artifact. **Do not merge `<reporting><configuration>` and `<build><configuration>` into a single concept.**

## 8. Complete Hands-On Lab: Java 17, Unit Tests, and Maven Site

We will create a **standalone** project using Java 17 and Maven 3.9.x. The lab demonstrates:

1. Build plugins: Compiler compiles Java, Surefire runs unit tests, JAR packages the artifact.
2. Site Plugin: coordinates the site lifecycle.
3. Reporting plugins: Project Info Reports (Summary/Dependencies/Plugins), Javadoc, and Surefire Report.
4. Two distinct output streams: build/test artifacts and HTML report pages.

### 8.1. Prerequisites and File Structure

Requirements:

- JDK 17+ with `javac` and `javadoc`.
- Maven 3.9.x or Maven Wrapper pointing to a compatible Maven 3 version.
- Access to Maven Central or a valid mirror/repository to download dependencies and plugins on the first run.
- No IDE, Docker, database, Spring Boot, or paid services required.

Structure:

~~~text
maven-plugin-roles-demo/
├── pom.xml
└── src/
    ├── main/
    │   └── java/dev/example/
    │       ├── Calculator.java
    │       └── Main.java
    └── test/
        └── java/dev/example/
            └── CalculatorTest.java
~~~

### 8.2. Complete `pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.example</groupId>
    <artifactId>maven-plugin-roles-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <name>Maven Plugin Roles Demo</name>
    <description>Java 17 build and reporting plugin lesson</description>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <project.reporting.outputEncoding>UTF-8</project.reporting.outputEncoding>
        <maven.compiler.release>17</maven.compiler.release>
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
                <version>3.14.0</version>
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

            <!-- Coordinates SITE lifecycle; not a report goal -->
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-site-plugin</artifactId>
                <version>3.21.0</version>
            </plugin>
        </plugins>
    </build>

    <reporting>
        <!-- Use only the reports selected in this section -->
        <excludeDefaults>true</excludeDefaults>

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
                            <report>plugins</report>
                        </reports>
                    </reportSet>
                </reportSets>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-javadoc-plugin</artifactId>
                <version>3.12.0</version>
                <reportSets>
                    <reportSet>
                        <reports>
                            <report>javadoc</report>
                        </reports>
                    </reportSet>
                </reportSets>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-report-plugin</artifactId>
                <version>3.6.0</version>
                <reportSets>
                    <reportSet>
                        <reports>
                            <!-- Read existing test results only -->
                            <report>report-only</report>
                        </reports>
                    </reportSet>
                </reportSets>
            </plugin>
        </plugins>
    </reporting>
</project>
~~~

**Explanation of each group:**

- `<packaging>jar</packaging>` gives Maven the default goal bindings for a JAR project.
- Compiler Plugin uses `<maven.compiler.release>17</maven.compiler.release>` to compile targeting Java 17 compatibility.
- Surefire Plugin runs tests according to naming conventions, using the JUnit 5 dependency with `scope=test`.
- JAR Plugin packages the main classes into `target/maven-plugin-roles-demo-1.0.0.jar`.
- Site Plugin `3.21.0` fits Maven 3.9.x, pinned so it does not rely on default plugin resolution.
- `excludeDefaults=true` makes it explicit that the site focuses only on the selected report goals (avoiding extra defaults outside the list).
- Project Info Reports Plugin generates `summary`, `dependencies`, and `plugins` pages.
- Javadoc Plugin generates Javadoc API pages.
- Surefire Report Plugin uses `report-only`: reads **previously generated** test XML, rather than treating report rendering as a step that re-runs tests.

**Important note on versions:** plugin versions must be checked for compatibility with your project's Maven/JDK; these versions are explicitly chosen so learners can reproduce the lab behavior on Maven 3.9.x. Do not take this lab's results as a guarantee that every Maven 4 or newer plugin release will behave identically.

### 8.3. Java 17 Code with Real Javadoc

Create `src/main/java/dev/example/Calculator.java`:

~~~java
package dev.example;

/**
 * Small arithmetic utility used to demonstrate Maven build and reporting.
 *
 * <p>The operations in this class are intentionally deterministic.</p>
 */
public final class Calculator {
    private Calculator() {
    }

    /**
     * Adds two integers.
     *
     * @param left the first operand
     * @param right the second operand
     * @return the arithmetic sum of the operands
     */
    public static int add(int left, int right) {
        return left + right;
    }
}
~~~

The file includes Javadoc for the class and public method so the Maven Javadoc Plugin generates real content instead of an empty report.

Create `src/main/java/dev/example/Main.java`:

~~~java
package dev.example;

/**
 * Demonstrates a tiny application packaged using Maven.
 */
public final class Main {
    private Main() {
    }

    /**
     * Runs the demo.
     *
     * @param args command-line arguments, unused
     */
    public static void main(String[] args) {
        System.out.println("Build plugin demo: " + Calculator.add(7, 5));
    }
}
~~~

`Main.java` does not need JUnit at runtime. Create the test file `src/test/java/dev/example/CalculatorTest.java`:

~~~java
package dev.example;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class CalculatorTest {
    @Test
    void addsTwoNumbers() {
        assertEquals(12, Calculator.add(7, 5));
    }
}
~~~

This JUnit 5 test works with `maven-surefire-plugin:3.5.2`, and the name `CalculatorTest` matches common test discovery patterns. Expected result: **one test, zero failures/errors/skips**.

### 8.4. Exercise A — Running Build Plugins

In the `maven-plugin-roles-demo` directory:

~~~bash
java -version
mvn -version
mvn -B -ntp clean verify
~~~

According to the POM, the main tasks take place:

~~~text
clean:clean                      -> removes previous build outputs
resources:resources             -> copies resources if present
compiler:compile                -> compiles Java 17
resources:testResources         -> copies test resources if present
compiler:testCompile            -> compiles CalculatorTest
surefire:test                   -> runs JUnit 5 test
jar:jar                         -> builds JAR
verify                          -> runs checks bound here, if any
~~~

The lines above are an **intended sequence pattern**, not a verbatim copy of Maven logs. The actual number of goals and displayed plugin versions may include additional items from Maven core.

After a successful build, inspect:

~~~text
target/
├── classes/dev/example/Calculator.class
├── classes/dev/example/Main.class
├── test-classes/dev/example/CalculatorTest.class
├── maven-plugin-roles-demo-1.0.0.jar
└── surefire-reports/
    ├── TEST-dev.example.CalculatorTest.xml
    └── dev.example.CalculatorTest.txt
~~~

**The exact file order in the diagram is not required**, and `target` also contains directories created by plugins. Observe the `.class` files, JAR, and XML test report. By default, the JAR plugin **does not** bundle the JUnit dependency into a regular JAR, and this JAR does not declare `Main-Class` in its manifest to run with `java -jar`.

Run the application directly with `classes` on the classpath:

~~~bash
java -cp target/classes dev.example.Main
~~~

**Exact stdout:**

~~~text
Build plugin demo: 12
~~~

The `java` command above runs the Java class standalone without requiring learners to install the Exec plugin or edit the manifest. This highlights the difference between **packaging a JAR** and **running the main class**, which are two separate steps.

### 8.5. Exercise B — Running Reporting Plugins

After `mvn clean verify` PASSES, run:

~~~bash
mvn -B -ntp site
~~~

Maven executes the site lifecycle and coordinates the report goals declared in `<reporting>`. After completion, expect to see files equivalent to:

~~~text
target/site/
├── index.html
├── summary.html
├── dependencies.html
├── plugins.html
├── apidocs/
│   └── index.html
└── surefire-report.html
~~~

Depending on the Site/Report Plugins, versions, theme/skin, and configuration, there will also be CSS, JS, images, and subpages. Once the site is generated successfully, start with `target/site/index.html`, then open the Project Reports menu to inspect the selected pages.

**How to open the output:**

- Linux/macOS: open `target/site/index.html` in a browser or file manager; some browsers restrict `file://` resources/paths, so a local HTTP server may be needed for full inspection.
- Windows: open `target\site\index.html` with a browser/file manager.

To confirm the test report was built from the XML **of the verify run just executed**, check both `target/surefire-reports` and `target/site/surefire-report.html`. Do not rely on the existence of the HTML file alone to assume the latest tests ran.

### 8.6. Comparing Results After Both Commands

| Check | After `mvn clean verify` | After subsequent `mvn site` |
| --- | --- | --- |
| `target/classes` | Present if compile succeeds | Not removed automatically; site does not replace `compile` |
| `target/*.jar` | Present if package succeeds | Site does not automatically generate a replacement JAR |
| `target/surefire-reports/TEST-*.xml` | Present if tests ran | `report-only` can read the XML again |
| `target/site/index.html` | Not created by `verify` in the sample POM | Present if site generation succeeds |
| `target/site/apidocs` | Not created by `verify` in the sample POM | Present if Javadoc report ran |
| `target/site/surefire-report.html` | Not created by `verify` in the sample POM | Present if report rendering succeeds |

They can be invoked together:

~~~bash
mvn -B -ntp clean verify site
~~~

In the demo POM, this is a concise way to check both build/test artifacts and documentation pages, because `verify` runs before `site`.

### 8.7. Exercise C — Separating Roles by Modifying the POM

To prove the difference yourself:

**Experiment 1:** keep `<build>` unchanged, temporarily remove the `maven-javadoc-plugin` entry from `<reporting>`, and run `mvn clean site`. The site may still have Project Info/Surefire Reports, but **do not expect new Javadoc from that entry**. Delete old site outputs to avoid mistaking old files; `mvn clean site` suits this test but does not replace `verify`.

**Experiment 2:** keep `<reporting>` but remove the `maven-surefire-plugin` entry from `<build>` of the sample POM. With `jar` packaging, Maven may still use the **default Surefire binding** whose version is chosen by packaging/Maven core, so tests **may not stop running**. This demonstrates that "removing a plugin declaration" does not necessarily disable a default lifecycle binding. To exclude a goal from the lifecycle, you must understand packaging/binding/skip/execution behavior and its impact on verification.

**Experiment 3:** change `<report>report-only</report>` to another report goal supported by the Surefire Report Plugin, such as `report`, and compare the behavior. With `report`, the plugin may additionally run tests or fork the lifecycle, making phase separation less clear. Revert to `report-only` after the experiment.

**Rule:** when testing the removal of a report, run on a **clean build** or delete old site outputs separately, then check that new files are actually generated; seeing files from a previous run does not prove the plugin just ran.

## 9. When to Use a Build Execution Plugin vs. a Reporting Plugin?

### 9.1. Choose a Build Goal When Creating or Verifying Artifacts

Scenarios:

- Need to ensure Java source compiles: `compiler:compile`.
- Need to know if unit tests PASS/FAIL: `surefire:test`, usually via `mvn test`/`mvn verify`.
- Need to run integration tests with setup/teardown: `failsafe:integration-test` and `failsafe:verify` bound to the right phases, usually invoked with `mvn verify`.
- Need a runnable/releasable JAR/war: `jar:jar` or the appropriate packaging plugin.
- Need to enforce a quality gate in CI: use the `check` goal of a quality plugin **bound to the appropriate phase**, so violations fail the build as configured.
- Need to generate a JaCoCo coverage report as an artifact for threshold checks: use `prepare-agent`, `report`, and `check` goals under the proper lifecycle/configuration, rather than merely displaying a site page.

Both build goals and report goals may output HTML files in some plugins, but pipeline quality depends on **which goal runs and whether there is a failure condition**, not on the file extension.

### 9.2. Choose a Reporting Goal When Publishing, Viewing, or Sharing Results

Scenarios:

- Onboarding documentation pages: Project Info Reports.
- Javadoc API browsable by package/class/method.
- Test result tables linking to test cases, durations, and failures.
- Style/static analysis reports for reviewers.
- HTML pages with an integrated menu across multiple reports.

Reporting plugins **do not automatically guarantee** fresh input data, do not replace Maven verification, and do not turn every warning into `BUILD FAILURE`. When a quality gate is needed, design the corresponding verification goal in the default lifecycle.

### 9.3. When One Plugin Has Both Build and Report Goals

For example, the Maven Checkstyle Plugin supports checking coding conventions during the build and generating a report for the site. A configuration can:

- Bind Checkstyle `check` to `verify` so CI FAILS on rule violations.
- Declare the Checkstyle report goal in `<reporting>` to produce HTML pages for readers.

The two tasks are related but have **different purposes**: one is **enforcement**, the other is **presentation**. Usually ruleset, excludes, version, and encoding need to be kept consistent, while still checking each goal's behavior.

## 10. Invoking a Reporting Goal Directly Is Not Like `mvn site`

Suppose you want to generate only Javadoc without needing the entire project website. You can invoke the Javadoc Plugin's goal directly:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-javadoc-plugin:3.12.0:javadoc
~~~

The result is standalone Javadoc documentation (output directory depends on the goal and configuration). It **does not run the full Site Plugin** and does not automatically create the Maven Site's Project Reports menu.

If you want a single Project Info report:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-project-info-reports-plugin:3.9.0:dependencies
~~~

This goal is marked as a report goal in Project Info Reports documentation, with its own output location when invoked directly, which can differ from where Maven Site places coordinated reports. Check the log and the `outputDirectory` parameter rather than assuming `target/site/dependencies.html` is a fixed path in both invocation styles.

**Configuration warning:** values in `<reporting><configuration>` **are not automatically used verbatim** in direct invocations. To configure a directly invoked goal, check `<build><plugins>`, execution/plugin configuration, and CLI parameters per the plugin documentation. Therefore:

~~~bash
mvn site
mvn javadoc:javadoc
~~~

may use the same plugin artifact but receive **different configurations** and produce outputs in different contexts.

### 10.1. Using `help:describe` to Identify Supported Goals

You can look up goal documentation directly:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:describe -Dplugin=org.apache.maven.plugins:maven-javadoc-plugin -Dgoal=javadoc -Ddetail
~~~

The goal of `help:describe` is to inspect information about a goal, its parameters, default phase, and plugin requirements. This command does not replace running the goal; it helps **determine how to invoke it properly**.

### 10.2. When Build Logs Show `site:site`

Do not interpret a `site:site` line as meaning every report goal ran. The Site Plugin may generate a site without a specific report, a report may be skipped, `excludeDefaults` may exclude default reports, a profile may be inactive, or a plugin may report no data.

Inspect the **log of each report goal**, the newly generated HTML files, and `<reporting>` in the effective POM.

## 11. `reportSets`, `excludeDefaults`, and Defaults

### 11.1. `reportSets` Selects Specific Report Goals

Example:

~~~xml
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
~~~

This is a **fragment under `<project>`**, not a complete POM. When `mvn site` runs and the report plugin operates properly, it generates the selected reports.

A valid report goal is a goal **published by that plugin**, not an arbitrary string invented by the user. If you declare `<report>java-code-report</report>` for a plugin without that goal, site generation can fail because the report cannot be found.

### 11.2. `excludeDefaults` and Project Info

The Site Plugin normally includes default Project Info reports if they are not excluded and the environment supports them. `<excludeDefaults>true</excludeDefaults>` is used when you want to avoid default reports outside your managed list.

**Do not misunderstand `excludeDefaults=true` as "disabling all report plugins."** It excludes default reports; report plugins/report sets **that you explicitly configure** can still run. In the lab, we intentionally pick three Project Info reports, so we do not need the full default set.

### 11.3. Without `reportSets` and Default Configuration

If a reporting plugin has no `<reportSets>`, the Site Plugin may use the list of **default report goals supported by the plugin**, depending on the plugin/version. For a plugin with many reports (like Project Info), this can create more pages than expected.

When a site grows large, proactively use `reportSets` to eliminate unnecessary reports, reduce site generation time, avoid extra dependency resolution, and avoid needing to configure SCM/issue trackers that have no data yet.

### 11.4. `reporting.outputDirectory`

The default site output is usually `${project.build.directory}/site`, i.e., `target/site` under the default project build directory. A POM can change `reporting.outputDirectory` or configure the Site Plugin to move the location.

If site generation succeeds but you cannot find files in `target/site`, check the **effective POM**, plugin output settings, and logs. Do not immediately assume Maven failed to generate reports.

## 12. Multi-Module and Parent: Which Module's Reports?

Suppose a project has:

~~~text
workspace/
├── pom.xml           (parent and aggregator, packaging=pom)
├── api/pom.xml       (library module)
└── service/pom.xml   (service module)
~~~

In a multi-module project:

- Each module has its own effective POM, dependencies, and build outputs.
- The parent POM can manage plugins and reporting configuration for modules to inherit according to Maven rules.
- Site generation can produce **per-module sites** or a module-site structure depending on how the reactor is invoked and configured.
- Some report goals are **aggregate** goals and process multiple modules; not every report automatically combines the entire reactor.
- **The Site Plugin warns** that links between module sites may not work properly if you simply generate local sites without staging them in a deployment structure.

Therefore, do not expect `mvn site` at the parent to produce only **a single page** containing statistics for all modules with uniform semantics. To build a multi-module site with proper links, refer to **Maven Site Plugin – Building a Multi-module Site**, the `site:stage` goal, and/or the aggregate capabilities of the relevant reporting plugins.

### Distinguishing Parent and Aggregator

`<parent>` creates a **configuration inheritance** relationship. `<modules>` defines **reactor modules**. One POM often serves both roles, though it is not required to.

If you define `<reporting>` in a parent, a child can only inherit that configuration according to inheritance rules if it actually declares `<parent>`. Merely listing the child in `<modules>` does not cause the child to inherit report plugins from the aggregator.

### Consistent Version Placement for Multiple Modules

Typically:

~~~text
parent pom.xml:
    build/pluginManagement  -> build plugin versions/configuration
    reporting/plugins       -> report plugins, reportSets, versions
    build/plugins           -> plugin executions intended across all modules (if appropriate)

child pom.xml:
    parent                  -> inheritance relationship
    build/plugins           -> use/override plugins as needed by the module
    reporting               -> add/override reports as needed
~~~

Do not force all modules to run heavy reports unnecessarily. Especially with Javadoc and JXR, a `packaging=pom` module has no Java sources, so the report may be empty; this is not necessarily an error.

## 13. CI/CD: Combining Build, Testing, and Report Generation

A pipeline can have two separate objectives:

1. **Quality gate**: ensure compile/test/verify PASS, blocking merges on red tests.
2. **Documentation artifact**: generate HTML pages for review or publishing.

A sensible sequence is usually:

~~~text
Checkout + JDK + Maven Wrapper
              |
              v
        ./mvnw clean verify
              |
              +--> JAR / class files
              +--> surefire/failsafe XML
              +--> checks PASS/FAIL
              |
              v  (if policy permits)
        ./mvnw site
              |
              +--> target/site/index.html
              +--> Javadoc / Project Info / Surefire report
              |
              v
     Upload target/site as CI artifact
          or publish approved website
~~~

Example **GitHub Actions steps** snippet, not a complete workflow:

~~~yaml
steps:
  - uses: actions/checkout@v4

  - uses: actions/setup-java@v4
    with:
      distribution: temurin
      java-version: '17'

  - name: Verify Java project
    run: ./mvnw -B -ntp clean verify

  - name: Generate Maven Site
    run: ./mvnw -B -ntp site

  - name: Save generated site
    uses: actions/upload-artifact@v4
    with:
      name: maven-site
      path: target/site/
~~~

This snippet assumes the repository **already has Maven Wrapper** (`mvnw` and the appropriate wrapper files). If not, use the Maven installed on the runner with a standardized version. A complete workflow also needs `on`, `jobs`, `runs-on`, and required CI permissions.

**Test failure scenario:** by default, if the `verify` step fails, subsequent steps do not run. If policy requires saving reports even when tests fail, you must design an appropriate artifact upload step (for example `if: always()` for the upload part) while preserving the CI failure status. Do not make the pipeline green just to collect HTML.

**Note on `report-only`:** if `site` runs in a different job from the test job, you must transfer the **test XML** and required inputs to that job; `report-only` cannot infer test counts out of thin air. An empty site on a clean runner may simply be because the source reports were not transferred.

### Should `mvn site-deploy` Run Automatically?

Only when a site server/site distribution management is defined, publishing credentials exist, and a content approval process is in place. `site-deploy` is not merely uploading a CI artifact; it can update a public or internal website. Do not run site publishing on every pull request unless permissions and sensitive content are controlled.

## 14. Troubleshooting and Common Misconceptions

### 14.1. "Added a reporting plugin, but `mvn verify` has no HTML report"

**Cause:** goals declared in `<reporting>` are for the site and are not automatically bound to `verify`.

**Fix:** run `mvn site` after the build. If you genuinely need a check in `verify`, configure an **appropriate build goal** capable of checking and failing, rather than just generating an HTML report.

### 14.2. "`mvn site` produces info pages, but no test report"

**Possible causes:** Surefire has not run, report XML does not exist, unit tests were not discovered, report plugin is misconfigured, `reportSets` is wrong, or the site was generated in a clean build/job.

**Fix:** run `mvn clean verify`, check `target/surefire-reports/TEST-*.xml`, then run `mvn site` and look for `target/site/surefire-report.html`. With `report-only`, do not expect it to re-run tests.

### 14.3. "Running `mvn site` produces no Javadoc"

**Possible causes:** Javadoc plugin is not declared under `reporting`, `reportSets` is missing the `javadoc` goal, there are no Java sources, Javadoc has syntax errors, or the toolchain/JDK is missing.

**Fix:** check Site/Javadoc Plugin logs, check `javac`/`javadoc`, `target/site/apidocs`, and `<reporting>` configuration. Avoid treating a Javadoc source syntax error as a Maven Site Plugin error.

### 14.4. "`mvn javadoc:javadoc` produces different output from `mvn site`"

**Cause:** direct goal invocation and site execution have **different configuration contexts**.

**Fix:** inspect `<build><plugins>`, `<reporting><plugins>`, `reportSets`, and goal parameters; verify output directories rather than treating the two commands as identical.

### 14.5. "Changed version/reportSet, yet site still contains old HTML"

**Cause:** files in `target/site` from a previous run remain, or build cache retained outputs.

**Fix:** use `mvn clean site` to observe a fresh site in appropriate experiments; if reports need test XML, run `mvn clean verify site` because `clean` deletes old XML. Do not delete `target` between `verify` and `site` if the site needs test reports.

### 14.6. "Added `<pluginManagement>`, yet the plugin goal doesn't run"

**Cause:** `pluginManagement` **manages configuration**; it does not automatically trigger every goal.

**Fix:** add an entry to `build/plugins` and `executions` if you want the goal to run automatically, or invoke the goal directly. Some goals have default packaging bindings; inspect the execution plan instead of guessing.

### 14.7. "Added plugin to `<build><plugins>`, yet `mvn package` did not generate a report"

**Cause:** that plugin may **not have a goal bound** to the project's default lifecycle. Specifically, report goals may only be integrated into the site when declared in `reporting`.

**Fix:** clarify the intent: for a **site report**, use `reporting` and `mvn site`; for a **build check**, bind the right goal/plugin to the appropriate phase.

### 14.8. "For Javadoc, running `mvn site` before `mvn test` is fine"

**Cause:** Javadoc can be generated from Java sources, but the Surefire HTML report needs test XML. Running `site` before `test` can yield an incomplete site.

**Fix:** use `mvn clean verify site` if the site needs reports from the build/test results of **the same run**.

### 14.9. "`mvn site-deploy` returns 401/403 or has no URL"

**Cause:** missing `distributionManagement/site`, credentials do not match the server ID, wrong server URL, insufficient publish permissions, or Wagon/protocol not configured.

**Fix:** distinguish **site publishing** from **artifact publishing**; verify the URL/ID and least-privilege permissions. Never paste tokens into the POM or CI logs.

### 14.10. "`mvn site` includes unwanted default pages"

**Cause:** default Project Info reports or multiple default report goals of a reporting plugin.

**Fix:** use `<excludeDefaults>true</excludeDefaults>` when appropriate and `<reportSets>` to list the needed reports.

### 14.11. "A plugin configured in two places causes inconsistent reports"

**Cause:** the plugin supports both build goals and report goals, while `<build>` and `<reporting>` are separate contexts; site has its own merge rules.

**Fix:** pin versions, verify effective configuration with `help:effective-pom`, know which goal runs from site and which runs directly, and simplify duplicate configuration.

### 14.12. "Maven reports site success, but opening via `file://` has issues"

**Cause:** browser restrictions on local files or resource paths, un-staged links between module sites, or inappropriate absolute paths.

**Fix:** check `target/site/index.html` and assets, then preview through an approved local HTTP server if needed; for multi-module projects, use appropriate site staging. Do not mistake a browser preview issue for a Java compilation error.

## 15. Reading the Execution Plan and Verifying Which Plugin Actually Ran

A POM may contain many plugin entries, but what you need to know is **which goals Maven actually invoked**. A reliable process:

**Step 1 — identify environment versions:**

~~~bash
mvn -version
~~~

Record Maven core, JVM, and OS. For projects with a wrapper, use `./mvnw -version` (Windows: `.\mvnw.cmd -version`) instead of guessing the system-wide `mvn`.

**Step 2 — inspect the effective POM:**

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom -Dverbose=true -Doutput=effective-pom.xml
~~~

Look for `build/plugins`, `build/pluginManagement`, `reporting/plugins`, and `reportSets`, especially values from the parent and active profiles. Help Plugin's `-Dverbose=true` is designed to help trace model source locations.

**Step 3 — inspect active profiles:**

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:active-profiles
~~~

Profiles can add or omit plugins under different conditions, so local builds and CI can yield different report outputs.

**Step 4 — run the target phases:**

~~~bash
mvn -B -ntp clean verify
mvn -B -ntp site
~~~

Read each goal's log. Look for `maven-compiler-plugin`, `maven-surefire-plugin`, and `maven-jar-plugin` in the default lifecycle, and `maven-site-plugin` along with reporting plugins during site generation.

**Step 5 — check output files:**

~~~text
maven-plugin-roles-demo-1.0.0.jar   -> build artifact
TEST-dev.example.CalculatorTest.xml -> test data
index.html                          -> site landing page
apidocs/index.html                  -> Javadoc
surefire-report.html                -> test result HTML page
~~~

Locate files in their respective directories and check timestamps/content. A file's presence **does not by itself prove** the goal just ran if old outputs were not cleaned.

**Step 6 — enable `-X` only when needed:**

~~~bash
mvn -X site
~~~

Debug output can help identify plugin versions, executions, and configurations, but logs are very long and may expose environment/repository/credentials information. Store and share carefully, and never publish raw logs containing sensitive data.

### Self-Check via the Filesystem

Linux/macOS:

~~~bash
test -f target/maven-plugin-roles-demo-1.0.0.jar && echo "JAR_EXISTS"
test -f target/site/index.html && echo "SITE_EXISTS"
test -f target/site/apidocs/index.html && echo "JAVADOC_EXISTS"
test -f target/site/surefire-report.html && echo "TEST_REPORT_EXISTS"
~~~

Each line prints only when the corresponding file exists. If both build and site succeed with the demo POM and default outputs, expect:

~~~text
JAR_EXISTS
SITE_EXISTS
JAVADOC_EXISTS
TEST_REPORT_EXISTS
~~~

Windows PowerShell:

~~~powershell
Test-Path .\target\maven-plugin-roles-demo-1.0.0.jar
Test-Path .\target\site\index.html
Test-Path .\target\site\apidocs\index.html
Test-Path .\target\site\surefire-report.html
~~~

The expected output for each line is `True` if the corresponding file was generated. If Javadoc or the Test Report is missing, inspect logs/reportSets/plugin versions rather than changing filenames to guessed paths.

## 16. Practice Exercises with Answers

**Exercise 1 — Identify the role.** `maven-compiler-plugin` is in `build/plugins` and runs `compiler:compile`. Is it a build plugin or a reporting plugin in this case?

**Answer:** build plugin/goal; it compiles Java source bytecode for the build, not a site page.

**Exercise 2 — Distinguish two commands.** Why did `mvn verify` PASS yet `target/site/index.html` does not exist?

**Answer:** `verify` belongs to the default lifecycle, while `site` belongs to the site lifecycle. `<reporting>` does not automatically bind reports to `verify`.

**Exercise 3 — Choose the right configuration.** You need the Summary and Dependencies pages from Project Info, without Team/SCM. Which section of the POM do you use?

**Answer:** `<reporting><plugins>` with `maven-project-info-reports-plugin` and `<reportSets>` selecting `summary` and `dependencies`. When you need to exclude default reports outside the list, deliberately set `excludeDefaults`.

**Exercise 4 — Test vs. test report.** What does Surefire Plugin do? What does Surefire Report Plugin do?

**Answer:** `surefire:test` runs unit tests and generates XML/TXT data; Surefire Report Plugin reads the results to generate HTML reports. `report-only` does not re-run tests.

**Exercise 5 — Is Javadoc strictly a reporting plugin?** If you use `mvn javadoc:javadoc` without running `mvn site`, can you generate Javadoc?

**Answer:** yes. One plugin can provide directly invocable goals and site report goals; configuration context and output may differ.

**Exercise 6 — `site-deploy`.** To publish a project's JAR to an artifact repo, do you run `mvn deploy` or `mvn site-deploy`?

**Answer:** `mvn deploy` (for project binary artifacts). `mvn site-deploy` is for the documentation website and requires appropriate `distributionManagement/site`.

**Exercise 7 — `pluginManagement`.** A parent only declares `maven-shade-plugin` in `pluginManagement`, and a module runs `mvn package`. Is an uber JAR guaranteed to be created?

**Answer:** no. A goal must be used/bound appropriately; managing versions does not create an execution.

**Exercise 8 — Stale/misleading reports.** CI generates a Surefire HTML report, but the test XML is from the previous day. Can the HTML be treated as proof that the current commit's tests PASSED?

**Answer:** no. The report must be tied to test XML from the same build run, and `mvn verify` must be confirmed successful; if build/tests fail, the FAIL status must be preserved.

**Exercise 9 — `reportSet`.** If the Site Plugin runs, and a reporting plugin has a `reportSet` containing only the `dependencies` goal, will it necessarily generate `summary.html`?

**Answer:** not from that report set. Default reports or other plugins might still generate similar pages if enabled; inspect `excludeDefaults` and the full configuration before concluding.

**Exercise 10 — Hands-on.** Run the demo POM in the order `mvn clean verify` then `mvn site`. List two files proving build/test and two files proving reporting.

**Suggested answer:** build/test: `target/maven-plugin-roles-demo-1.0.0.jar`, `target/surefire-reports/TEST-dev.example.CalculatorTest.xml`. Reporting: `target/site/index.html`, `target/site/apidocs/index.html` or `target/site/surefire-report.html`.

## 17. Checklist for Selecting and Managing Plugins in a Project

- [ ] Clearly know the **responsibility** you want to perform: building artifacts, checking quality, or publishing reports.
- [ ] Distinguish plugin, goal, execution, and lifecycle phase.
- [ ] Pin versions of important Maven plugins; use Wrapper/parent POM when reproducibility is needed.
- [ ] Place build goals and lifecycle executions under `<build><plugins>` when appropriate.
- [ ] Use `<build><pluginManagement>` to manage versions/configuration, without assuming it runs goals automatically.
- [ ] Place reporting plugins under `<reporting><plugins>`, specifying versions explicitly.
- [ ] Use `<reportSets>` to select report goals and avoid generating unnecessary reports.
- [ ] Understand `<excludeDefaults>` and default Project Info reports.
- [ ] Distinguish Maven Site Plugin coordinating the site from reporting plugins generating report content.
- [ ] Do not confuse `mvn verify` with `mvn site`, or `mvn deploy` with `mvn site-deploy`.
- [ ] If reports use Surefire/Failsafe/coverage inputs, ensure source data is generated in the right build.
- [ ] Build quality gates using build checking goals if CI should FAIL when criteria are not met.
- [ ] Verify Javadoc/test report/site in the actual output directory.
- [ ] If a directly invoked goal produces different output from site, compare `build` vs. `reporting` configuration.
- [ ] In multi-module projects, check the effective POM, report aggregation, and site staging.
- [ ] Do not expose tokens/credentials or internal details from Maven debug/effective-settings on a public site.
- [ ] After editing plugins/reportSets, verify with a clean build and fresh site, avoiding stale files.
- [ ] When upgrading Maven core or major plugin versions, read compatibility/migration guides and re-run both tests and site.

## 18. Official Apache Maven References

1. [Guide to Configuring Plug-ins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html) — distinguishing build/report plugins, `executions`, `reportSets`, direct vs. site configuration.
2. [Available Maven Plugins](https://maven.apache.org/plugins/) — catalog of build plugins, reporting plugins, and plugins supporting both roles.
3. [Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html) — default, clean, and site lifecycles; phases and goal bindings.
4. [Apache Maven POM Reference](https://maven.apache.org/pom.html) — `build/plugins`, `pluginManagement`, `reporting/plugins`, `excludeDefaults`, and `reportSets`.
5. [Apache Maven Site Plugin](https://maven.apache.org/plugins/maven-site-plugin/) — `site:site`, `site:deploy`, report configuration, and multi-module sites.
6. [Maven Site Plugin 3.21.0 Documentation](https://maven.apache.org/plugins-archives/maven-site-plugin-3.21.0/plugin-info.html) — plugin version used in the lab and Maven/JDK requirements.
7. [Maven Project Info Reports Plugin](https://maven.apache.org/plugins/maven-project-info-reports-plugin/) — report goals such as `summary`, `dependencies`, and `plugins`.
8. [Maven Project Info Reports — Selective Reports](https://maven.apache.org/plugins/maven-project-info-reports-plugin/examples/selective-reports.html) — `reportSets` to select reports.
9. [Maven Javadoc Plugin — Usage](https://maven.apache.org/plugins/maven-javadoc-plugin/usage.html) — Javadoc under `reporting` and when invoked standalone.
10. [Maven Surefire Report Plugin](https://maven.apache.org/surefire/maven-surefire-report-plugin/) — generating HTML reports from XML results and distinguishing `report`/`report-only`.
11. [Maven Surefire Report Plugin — Usage](https://maven.apache.org/surefire/maven-surefire-report-plugin/usage.html) — reporting configuration in the site.
12. [Guide to Developing Java Report Plugins](https://maven.apache.org/guides/plugin/guide-java-report-plugin-development.html) — how a Maven plugin can implement regular goals and report goals.
