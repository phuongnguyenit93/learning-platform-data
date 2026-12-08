# Build Plugins and Reporting Plugins in Maven Documentation Generation

> **Build Tool Maven · Documentation and Site**  
> Hands-on practice with Maven 3.9.x, Java 17, Maven Site Plugin 3.22.0, Javadoc Plugin 3.12.0, Project Info Reports Plugin 3.9.0, and Surefire/Surefire Report Plugin 3.6.1. The goal is to properly understand the two plugin configuration locations, the Markdown → HTML documentation generation flow, Javadoc/test/dependency reports, Javadoc JAR artifacts, and how to verify data before publishing the website.

## 1. The Problem: Why Do `mvn package` and `mvn site` Produce Different Output?

A Maven project can produce an executable application JAR, Javadoc API documentation, test reports, dependency statistics, and a project website. Not all of these tasks are triggered by the same lifecycle.

Two important locations in the POM:

```xml
<build>
    <plugins>
        <!-- Plugin goals used when building the project -->
    </plugins>
</build>

<reporting>
    <plugins>
        <!-- Report goals used when generating the documentation website -->
    </plugins>
</reporting>
```

- A **build plugin** is declared under `<build>`. Its goal is executed if it is bound to a phase, invoked directly, or has a corresponding default binding. For example, Compiler Plugin compiles Java, Surefire Plugin runs unit tests, JAR Plugin packages the JAR, and Javadoc Plugin has a goal that creates a classified Javadoc artifact.
- A **reporting plugin** is declared under `<reporting>`. Maven Site Plugin takes the selected reporting goals, executes them, and integrates the results into the HTML site bundle.
- **Maven Site Plugin** is the plugin that orchestrates the site lifecycle. It uses Apache Doxia to parse Markdown/APT/XDoc, Doxia Sitetools to render HTML/skin/navigation, and Maven Reporting Executor to invoke report goals.
- **A single plugin can serve both roles**. Javadoc Plugin has the `jar` goal to attach documentation as an artifact and the `javadoc` report goal to render API pages in the website.

Key takeaway: **a plugin appearing in the POM does not mean every goal of that plugin will be executed**.

### 1.1. Comparison Table

| Aspect | Build plugin | Reporting plugin |
| --- | --- | --- |
| Declaration location | `<build><plugins>` | `<reporting><plugins>` |
| Goal selection | `<executions><execution><goals>` | `<reportSets><reportSet><reports>` |
| Typical trigger | `mvn compile`, `test`, `package`, `verify`, or CLI goal | `mvn site` |
| Typical output | `.class`, JAR, XML test reports, Javadoc JAR | HTML reports, API pages in `target/site` |
| Examples | `maven-surefire-plugin:test`, `maven-javadoc-plugin:jar` | `maven-surefire-report-plugin:report-only`, `maven-javadoc-plugin:javadoc` |
| Guarantees tests ran? | Only when the runner actually executes | **No**, the report may use stale XML |
| Auto-deploys? | No | No, requires separate site deployment |

### 1.2. Two Common Wrong Conclusions

First misconception: "Javadoc Plugin is already declared in `<reporting>`, so `mvn package` automatically produces `-javadoc.jar`."

Second misconception: "`mvn site` generates green Surefire HTML, so all tests just ran in that invocation."

Neither is true. **A Javadoc JAR requires a build goal**, and **Surefire report HTML reads test data**—the report itself does not replace the test runner.

## 2. Three Maven Lifecycles

Maven has three main lifecycles:

```text
clean:
  pre-clean -> clean -> post-clean

default (abbreviated):
  validate -> compile -> test -> package -> verify -> install -> deploy

site:
  pre-site -> site -> post-site -> site-deploy
```

The default lifecycle also includes intermediate phases such as `process-resources`, `test-compile`, `integration-test`, and `post-integration-test`. The diagram focuses on the milestones relevant to this lesson.

### 2.1. `mvn clean package`

For a Java project with `<packaging>jar</packaging>`, this command typically deletes previous outputs, compiles main/test Java sources, runs unit tests, creates the main JAR, and runs **additional goals bound to `package`**. If Javadoc Plugin's `jar` goal is configured in the `package` phase, Maven also produces the classified Javadoc JAR.

**It does not automatically run all report goals in `<reporting>`**. Therefore, you cannot infer that the `target/site` website exists solely from a `BUILD SUCCESS` of `package`.

### 2.2. `mvn site`

This command triggers the **site lifecycle**, using Maven Site Plugin to generate HTML from source documentation and selected reports. The default output directory is typically:

```text
target/site/
```

**It is not equivalent to `mvn clean verify site`.** Some report goals have their own dependency resolution or lifecycle requirements, but you must not use that to prove that all unit/integration tests just ran.

### 2.3. Command for Fresh Documentation and Test Reports

When you need a site reporting the results of the current checkout:

```bash
mvn -B clean verify site
```

This command executes build/test up to `verify` and then generates the site. However, if the project uses `-DskipTests`, fails to discover tests, or a report goal does not pick up the right XML, **you must inspect logs and XML** rather than looking only at the exit code.

### 2.4. `mvn site:site` Differs from `mvn site`

`site:site` is a **goal** of Maven Site Plugin. `site` is a **phase** in the site lifecycle. Invoking a lifecycle phase allows goals bound to preceding site phases to run according to Maven's model; invoking a goal directly does not necessarily execute all phases before it.

You can invoke the explicit plugin/version when debugging:

```bash
mvn org.apache.maven.plugins:maven-site-plugin:3.22.0:site
```

However, to build documentation from a project POM, you normally use `mvn site` and pin the Site Plugin version.

## 3. Site Plugin, Doxia, and Site Descriptor

Typical site sources:

```text
src/site/
├── markdown/index.md
├── markdown/guide.md
├── apt/
├── xdoc/
├── resources/
│   ├── css/site.css
│   └── images/logo.png
└── site.xml
```

In this lab, only two Markdown files and `site.xml` are needed. The APT/XDoc/resources directories are listed so you recognize other documentation sources supported by Site Plugin.

Workflow:

```text
src/site/markdown/*.md
          |
      Apache Doxia
          |
     Site Renderer + skin + navigation
          |
          +--> report goals in <reporting>
          |
          v
    target/site/*.html
```

**`src/site/markdown` differs from `src/main/resources`**: the former is for the site, while the latter holds application resources copied to the classpath/JAR. Simply creating a Markdown file does not mean the Java runtime will load it.

### 3.1. HTML Paths After Rendering

For example:

```text
src/site/markdown/index.md  ->  target/site/index.html
src/site/markdown/guide.md  ->  target/site/guide.html
```

Therefore, links inside Markdown should use the target HTML filename:

```markdown
See [Guide](guide.html).
```

Do not direct site readers to the filesystem path `src/site/markdown/guide.md`.

### 3.2. What Does `site.xml` Do?

`site.xml` is the **site descriptor**; it designs menus, site title, navigation, banners, and skin. It is **not** `pom.xml`, does not declare Maven dependencies, and does not directly bind report goals.

Example:

```xml
<site name="Maven Site Lab">
    <body>
        <menu name="Documentation">
            <item name="Overview" href="index.html" />
            <item name="Guide" href="guide.html" />
        </menu>
        <menu ref="reports" />
    </body>
</site>
```

`menu ref="reports"` displays links to reports that the site generator has. It does not automatically generate reports if the corresponding reporting plugin has not been configured or executed.

## 4. `executions` Differs from `reportSets`

Building a Javadoc JAR uses:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-javadoc-plugin</artifactId>
    <version>3.12.0</version>
    <executions>
        <execution>
            <id>attach-api-docs</id>
            <phase>package</phase>
            <goals>
                <goal>jar</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

Reporting Javadoc HTML uses:

```xml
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
```

**These two examples are fragments placed in two different sections of the POM**. The build fragment goes under `<build><plugins>`; the reporting fragment goes under `<reporting><plugins>`.

In build, `<execution>` has a phase and goals. In reporting, `<reportSets>` has report goal names. Putting `<goal>` inside `<reports>` or `<report>` inside build `<goals>` is not a valid equivalent configuration.

### 4.1. When `reportSets` Is Omitted

Site Plugin may run **all reporting goals** provided by the plugin by default. Some report plugins have aggregate goals, which can make the site large, duplicate reports, or perform unnecessary work. An easy way to control this is to explicitly list the reports you actually want rendered.

### 4.2. `pluginManagement` Only Manages, It Does Not Arbitrarily Auto-Bind

`<build><pluginManagement>` is a good place to pin shared versions/configurations. However, putting Maven Javadoc Plugin only in `pluginManagement` does not automatically cause `javadoc:jar` to run during `package`. An explicit execution in `<build><plugins>` is needed if there is no suitable default binding.

## 5. Runnable Java 17 Project: JAR, Javadoc JAR, HTML Site, and Test Report

This project demonstrates **four different types of outputs**:

1. Main JAR.
2. Classified **Javadoc JAR** generated by a build plugin.
3. Surefire XML/text generated by JUnit tests executed by the runner.
4. HTML website from Markdown and reporting plugins.

### 5.1. Directory Structure

```text
maven-site-lab/
├── pom.xml
└── src/
    ├── main/java/org/example/site/
    │   ├── Calculator.java
    │   └── App.java
    ├── test/java/org/example/site/
    │   └── CalculatorTest.java
    └── site/
        ├── site.xml
        └── markdown/
            ├── index.md
            └── guide.md
```

Use **JDK 17+**, Maven **3.9.x**, and a repository/mirror for plugins/dependencies when initial downloads are needed.

### 5.2. Complete `pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>org.example</groupId>
    <artifactId>maven-site-lab</artifactId>
    <version>1.0.0</version>
    <name>Maven Site Lab</name>
    <description>Documenting build and reporting plugins</description>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <project.reporting.outputEncoding>UTF-8</project.reporting.outputEncoding>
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
                <version>3.14.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.6.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-javadoc-plugin</artifactId>
                <version>3.12.0</version>
                <executions>
                    <execution>
                        <id>attach-javadoc-jar</id>
                        <phase>package</phase>
                        <goals>
                            <goal>jar</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-site-plugin</artifactId>
                <version>3.22.0</version>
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
                            <report>plugins</report>
                        </reports>
                    </reportSet>
                </reportSets>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-javadoc-plugin</artifactId>
                <version>3.12.0</version>
                <configuration>
                    <show>public</show>
                </configuration>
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
                <version>3.6.1</version>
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

**Plugins in the POM have distinct roles:**

| Plugin | Role | Result |
| --- | --- | --- |
| Compiler 3.14.1 | Build | Java classes |
| Surefire 3.6.1 | Build | Runs JUnit, generates test XML |
| Javadoc 3.12.0 | Build | `javadoc:jar` at `package` |
| Site 3.22.0 | Build/site lifecycle | Builds the website |
| Project Info Reports 3.9.0 | Reporting | Summary/dependencies/plugins HTML |
| Javadoc 3.12.0 | Reporting | API HTML pages |
| Surefire Report 3.6.1 | Reporting | HTML from test XML, does not re-run tests |

This is a complete POM, not a collection of disconnected snippets.

### 5.3. `src/main/java/org/example/site/Calculator.java`

```java
package org.example.site;

/**
 * Small integer arithmetic library.
 */
public final class Calculator {
    private Calculator() {
    }

    /**
     * Adds two integer values.
     *
     * @param first first addend
     * @param second second addend
     * @return the arithmetic sum, using int overflow semantics
     */
    public static int add(int first, int second) {
        return first + second;
    }
}
```

This is a Java 17 source file with **valid Javadoc comments in the final version**. `@param`/`@return` descriptions help generate meaningful API docs instead of just a list of method signatures.

### 5.4. `src/main/java/org/example/site/App.java`

```java
package org.example.site;

/**
 * Console entry point for the site demonstration.
 */
public final class App {
    private App() {
    }

    /**
     * Runs the sample program.
     *
     * @param args ignored command-line arguments
     */
    public static void main(String[] args) {
        System.out.println("2 + 3 = " + Calculator.add(2, 3));
    }
}
```

After compilation:

```bash
java -cp target/classes org.example.site.App
```

**Exact stdout:**

```text
2 + 3 = 5
```

The POM does not set `Main-Class` for the main JAR; therefore, do **not** assume `java -jar target/maven-site-lab-1.0.0.jar` will run.

### 5.5. `src/test/java/org/example/site/CalculatorTest.java`

```java
package org.example.site;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class CalculatorTest {
    @Test
    void addsPositive() {
        assertEquals(5, Calculator.add(2, 3));
    }

    @Test
    void addsNegative() {
        assertEquals(-2, Calculator.add(-5, 3));
    }
}
```

There are **two tests**, named according to Surefire default test discovery. When run with Surefire 3.6.1 and JUnit Jupiter, the expected key summary line is:

```text
Tests run: 2, Failures: 0, Errors: 0, Skipped: 0
```

This is an **illustrative summary line**, not the full Maven stdout.

### 5.6. `src/site/markdown/index.md`

```markdown
# Maven Site Lab

This project demonstrates build plugins and reporting plugins.

- The main JAR and Javadoc JAR are build outputs.
- The HTML website and reports are outputs of the site lifecycle.

See more in the [Guide](guide.html).
```

### 5.7. `src/site/markdown/guide.md`

```markdown
# Documentation Website Generation Workflow

1. Run `mvn clean verify`.
2. Run `mvn site`.
3. Open `target/site/index.html`.

The Javadoc JAR is generated during `package`.
The Javadoc HTML report is generated when running `site`.
The Surefire HTML report reads XML produced by the `test` step.
```

Doxia renders these Markdown files into `target/site/index.html` and `target/site/guide.html`.

### 5.8. `src/site/site.xml`

```xml
<site name="Maven Site Lab">
    <body>
        <menu name="Documentation">
            <item name="Overview" href="index.html" />
            <item name="Guide" href="guide.html" />
        </menu>
        <menu ref="reports" />
    </body>
</site>
```

The **Documentation** menu points to pages you authored; the **reports** menu points to reports from plugin goals. Editing the site descriptor alone does not cause additional report plugins to run.

## 6. Experiment A — Build Plugin Runs Up to `package`

At the project root:

```bash
java -version
javac -version
mvn -version
mvn -B clean package
```

Important expected files:

```text
target/classes/org/example/site/Calculator.class
target/classes/org/example/site/App.class
target/test-classes/org/example/site/CalculatorTest.class
target/surefire-reports/TEST-org.example.site.CalculatorTest.xml
target/maven-site-lab-1.0.0.jar
target/maven-site-lab-1.0.0-javadoc.jar
target/apidocs/index.html
```

The command:

```bash
jar tf target/maven-site-lab-1.0.0-javadoc.jar
```

is used to inspect the HTML API docs packaged inside the classified artifact. The main JAR contains `.class` files; `-javadoc.jar` contains HTML documentation and does not itself create an executable Java program.

**Important:** `target/apidocs` is the common Javadoc output when running a standalone/build-oriented goal. It is **different** from `target/site/apidocs`, which is for the Javadoc report inside the website.

If `target/site/index.html` does not exist after `mvn clean package`, that is **expected** because the site lifecycle has not been invoked.

## 7. Experiment B — Website and Reporting Goals

Run:

```bash
mvn -B clean verify site
```

Typically, you will get:

```text
target/site/
├── index.html
├── guide.html
├── apidocs/
│   └── index.html
├── css/
│   └── ...
└── [selected HTML report pages]
```

This is only a **partial output tree**, not a guarantee of every filename. Themes/skins and report plugins may add CSS, JS, images, and various HTML pages with different names.

Pages/items to verify:

1. The Markdown page `index.html`, with a link to `guide.html`.
2. The Documentation menu containing the two links declared by `site.xml`.
3. The Project Reports menu or corresponding report links.
4. Public API Javadoc containing `Calculator.add` and `App.main`.
5. Project summary report, dependencies report, and plugins report.
6. Surefire HTML report showing metrics from the current test XML.

**`BUILD SUCCESS` is only a necessary condition**; it does not replace checking links/HTML or report data.

### 7.1. How to View the Site Locally

The HTML bundle in `target/site` consists of **static files**. You can open `target/site/index.html` in a browser via a file explorer. On macOS:

```bash
open target/site/index.html
```

On Linux with a desktop environment:

```bash
xdg-open target/site/index.html
```

On Windows PowerShell, use File Explorer or:

```powershell
Invoke-Item .\target\site\index.html
```

When checking assets/relative links, you can also serve the site using a local static HTTP server. You do not need to deploy to the Internet to complete this lab.

### 7.2. Reading the Test Report at the Right Time

The Surefire runner writes:

```text
target/surefire-reports/TEST-org.example.site.CalculatorTest.xml
```

Meanwhile, Surefire Report Plugin converts those results into an **HTML report in the site**. If you only run `mvn site` after an older build, old XML files may still remain, so green HTML might reflect yesterday's results.

For CI, use `mvn clean verify site`, read Surefire logs and XML, check test counts/analyze failures, and only then mark the test suite as PASS.

### 7.3. Do Not Confuse Goal Outputs

```text
target/maven-site-lab-1.0.0.jar         -> main artifact
target/maven-site-lab-1.0.0-javadoc.jar -> classified documentation artifact
target/apidocs/                         -> standalone/build Javadoc output
target/site/apidocs/                    -> website Javadoc report
target/site/index.html                  -> website home
target/surefire-reports/                -> XML/text test results
```

A Javadoc JAR **does not replace the Javadoc website**; having API pages on the website does not mean `-javadoc.jar` has been installed/deployed.

## 8. Surefire Runner and Surefire Report Plugin Are Two Separate Components

**Maven Surefire Plugin** (`surefire:test`) typically runs when Maven goes through the `test` phase in the Java JAR lifecycle. It discovers/runs JUnit tests and generates XML/text results.

**Maven Surefire Report Plugin** (`surefire-report:report-only`) reads those XML results to generate the HTML report. The `report-only` goal **does not run tests**, making it suitable when tests have already been run before site generation.

### 8.1. Two Configuration Locations

Build:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>3.6.1</version>
</plugin>
```

Reporting:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-report-plugin</artifactId>
    <version>3.6.1</version>
    <reportSets>
        <reportSet>
            <reports>
                <report>report-only</report>
            </reports>
        </reportSet>
    </reportSets>
</plugin>
```

These fragments are not application dependencies; do not put the report plugin into `<dependencies>` just to get HTML.

### 8.2. Failsafe/Integration Tests Have a Separate Report

If a project uses Maven Failsafe Plugin for integration tests in the `integration-test`/`verify` phases, Surefire Report Plugin has the **`failsafe-report-only`** goal to render the corresponding Failsafe results. It does not automatically spin up databases, servers, or execute integration tests.

Do not treat Surefire `report-only` as an all-encompassing parser for test results from every plugin.

## 9. What Data Does Project Info Reports Plugin Collect?

`maven-project-info-reports-plugin` has many reporting goals:

| Goal | Data |
| --- | --- |
| `summary` | Project overview information |
| `dependencies` | Dependencies and metadata |
| `plugins` | Plugin configuration |
| `dependency-management` | Managed version policies |
| `plugin-management` | Plugin versions/management |
| `licenses` | License metadata |
| `team` | Developers/contributors |
| `scm` | SCM metadata |
| `modules` | Aggregator modules |

Many reports may lack data if the project POM does not declare the corresponding sections. That is why the lab chooses `summary`, `dependencies`, and `plugins`, without inventing fake SCM/team/license names.

### 9.1. `reportSets` Helps Scope Clearly

```xml
<reportSets>
    <reportSet>
        <reports>
            <report>summary</report>
            <report>dependencies</report>
            <report>plugins</report>
        </reports>
    </reportSet>
</reportSets>
```

Without `reportSets`, the plugin may run more report goals than expected, especially when aggregate reports exist.

### 9.2. `excludeDefaults`

Reporting has an optional configuration:

```xml
<reporting>
    <excludeDefaults>true</excludeDefaults>
    <plugins>
        <!-- Explicitly declared reports -->
    </plugins>
</reporting>
```

This is an **advanced fragment**, not included in the lab POM. It controls **default reports** that the site generator normally adds. Do not misunderstand `excludeDefaults=true` as disabling all explicitly declared reporting goals.

### 9.3. Output Directory of a Reporting Goal

Many reporting goals have an `outputDirectory` parameter. When invoked **standalone**, the output path may follow the goal configuration. When Site Plugin invokes the goal **for website integration**, Site Plugin determines the shared output directory.

Therefore, the output of:

```bash
mvn project-info-reports:dependencies
```

is not necessarily at the same path as the dependencies page generated via:

```bash
mvn site
```

Always check the actual output and the Site Plugin docs.

## 10. Javadoc Plugin: Build Config and Reporting Config Can Differ

Javadoc Plugin 3.12.0 supports both contexts.

Build example:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-javadoc-plugin</artifactId>
            <version>3.12.0</version>
            <configuration>
                <show>private</show>
            </configuration>
        </plugin>
    </plugins>
</build>
```

Reporting example:

```xml
<reporting>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-javadoc-plugin</artifactId>
            <version>3.12.0</version>
            <configuration>
                <show>public</show>
            </configuration>
        </plugin>
    </plugins>
</reporting>
```

These two snippets **only illustrate** configuration differences and do not need to be added to the lab POM. The Apache Maven Javadoc Plugin documentation explicitly states that configurations from build and reporting **do not necessarily share the same merge behavior**. `mvn site` may select public API docs, whereas a standalone Javadoc goal may apply a different configuration.

### 10.1. Errors When Rendering Javadoc

Common errors:

- Type/member in `{@link ...}` does not exist.
- Invalid Javadoc HTML tags.
- Missing dependencies on the documentation classpath.
- JDK toolchain does not match source/release.
- Package/module name changed, but comments were not updated.
- Inconsistent project `doclint` or source level configuration.

Do not disable `doclint`/`failOnError` by default to hide documentation errors. Fix comments, API references, or dependencies properly.

### 10.2. Javadoc JAR Differs from Source JAR

- `artifactId-version.jar`: compiled classes/resources.
- `artifactId-version-javadoc.jar`: API HTML documentation.
- `artifactId-version-sources.jar`: Java source files, typically using Maven Source Plugin.

Do not confuse artifact types when uploading or verifying a dependency repository.

## 11. Multi-Module Sites and Aggregate Reports

A reactor may consist of:

```text
parent (packaging=pom)
├── api
├── implementation
└── application
```

When running `site` from the reactor, each module can produce its own output under `target/site`. However, **module links on the local filesystem are not guaranteed to match** the deployed URL layout after publishing.

Maven Site Plugin supports:

```bash
mvn site
mvn site:stage
```

to verify the **staged site layout** and cross-module links. `site:stage` may require a valid `distributionManagement.site` or corresponding staging configuration.

### 11.1. Reporting Inheritance

If a parent POM declares a reporting plugin, children may inherit/merge the configuration. `aggregate` goals of Javadoc/JXR/Checkstyle or other plugins may require a separate `reportSet`, and `<inherited>false</inherited>` when you do not want them to run on each child.

A **per-module report** is not the same as an **aggregate report**: the former describes a single module, while the latter combines data across modules. When selecting only a reactor subset with `-pl`, aggregate reports may also omit modules. Do not assume a site at the root always contains all API pages for every module without verifying.

### 11.2. Site Deployment and Artifact Deployment

A POM can configure:

```xml
<distributionManagement>
    <site>
        <id>documentation-site</id>
        <url>file:///var/www/maven-site-lab</url>
    </site>
</distributionManagement>
```

This **is only an example fragment for a Unix system with an appropriate directory and permissions**, not part of the runnable POM. `mvn site:deploy` can write to the destination, so do not test-run it without configuring an authorized destination.

**`mvn deploy` does not automatically upload the HTML site**: it publishes JAR/POM artifacts according to repository configuration. Separate the two workflows in CI to prevent unintended site exposure.

## 12. CI: Quality Gate for Documentation and Reports

A pipeline can do the following:

```text
Checkout source
    |
mvn clean verify
    +-- Java classes
    +-- JUnit XML/text reports
    +-- Main JAR and Javadoc JAR
    |
mvn site
    +-- Markdown -> HTML via Doxia
    +-- Javadoc reporting HTML
    +-- Project Info Reports HTML
    +-- Surefire Report HTML from XML
    |
Check outputs, links, freshness, sensitive information
    |
Upload target/site to CI artifacts or publish under control
```

Use a single command if you want simplicity:

```bash
mvn -B -V clean verify site
```

### 12.1. Things That Must Be Checked

- Surefire logs confirm the expected number of tests actually ran.
- `target/surefire-reports` contains XML from the current checkout.
- `target/site/index.html` and `guide.html` have the right content.
- The report menu has valid links; pages are generated.
- API Javadoc contains the public classes/methods to be published.
- `-javadoc.jar` exists if the pipeline intends to publish the classified artifact.
- HTML encoding, links, CSS, and images work.
- The site does not leak credentials, tokens, or internal-only repository URLs.
- No **empty** report section is treated as a passing check.
- An owner/approval process exists when deploying publicly.

**Looking only at `BUILD SUCCESS` is not enough to declare the website/documentation as meeting quality standards.**

### 12.2. Difference Between a Quality Gate and a Report

A PMD/Checkstyle report may **display violations** while the site still renders successfully. If you need CI to fail, you must use a build-time **check goal** with an appropriate policy. A reporting goal is a presentation channel, not a quality gate by default.

Similarly, Surefire Report Plugin does not replace `surefire:test`. If you want to block merges when tests fail, the test runner must actually run and the Maven build must fail.

### 12.3. A Public Site Can Expose Metadata

Project Info reports can expose module names, dependency versions, SCM URLs, developers/team, or repository URLs if declared in the POM. Inspect the generated HTML before going public, and avoid leaving tokens/passwords in the POM or site source. `site` succeeding does not mean the content is safe to share.

## 13. Troubleshooting

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `mvn package` does not create `target/site` | Site lifecycle has not been run | `mvn site` |
| Javadoc JAR exists, no Javadoc in site | Only build `javadoc:jar` is bound | Add Javadoc reporting goal |
| Javadoc HTML in site exists, no `-javadoc.jar` | Only report goal is configured | Bind build goal `jar` to `package` |
| Plugin only in `pluginManagement` | No execution configured | Add plugin/execution when needed |
| Reporting plugin only in `build` | No report configuration | Add `<reporting><plugins>` |
| Report does not appear | Wrong goal name/`reportSets` | Check `<report>` and plugin docs |
| Used `<goal>` inside `<reports>` | Invalid syntax | Use `<report>` |
| Site does not show Markdown | Wrong `src/site/markdown` path | Check file path/Doxia |
| Menu missing Project Reports | Missing `menu ref="reports"` | Fix `site.xml` |
| Empty Surefire HTML | No XML, tests skipped | `mvn clean verify site`, inspect runner |
| Green Surefire HTML, but from old build | XML left over from previous invocation | Clean and inspect test logs |
| Javadoc reports error | Link/type/doclint/classpath | Fix comments/API/release |
| More site reports than expected | `reportSets` not configured | Select specific report goals |
| `java -jar` reports missing Main-Class | Main JAR has no entry point configured | `java -cp target/classes org.example.site.App` |
| Broken multi-module links | Local layout differs from deployment | Use site staging |
| Maven Site Plugin 2.x on Maven 3 missing reports | 2.x plugin not supported like 3.x | Upgrade site plugin version |
| `mvn deploy` has no HTML | Artifact deploy differs from site deploy | Use site workflow |
| `site:deploy` 403/transport error | Missing credentials/URL/Wagon | Check authorized destination |
| Site has garbled Vietnamese characters | Source/report encoding mismatch | Use UTF-8, inspect output |
| Site HTML exposes private metadata | POM report extracts internal data | Review before publishing |

### 13.1. Sequential Inspection Procedure

```bash
mvn -version
mvn help:effective-pom -Doutput=effective-pom.xml
mvn -B clean verify site
```

Inspect:

1. `build.plugins` and `reporting.plugins`.
2. `reportSets` has valid goals.
3. `src/site/markdown`, `src/site/site.xml`.
4. Surefire XML and test count.
5. Main JAR/Javadoc JAR.
6. `target/site` and actual report pages.
7. Javadoc links and content.
8. Site deploy URL (only when publishing is needed).

When debugging is needed:

```bash
mvn -X site
```

`-X` logs may contain internal paths, proxies, and repository URLs; filter sensitive information before sharing.

## 14. Self-Check Questions

**1.** Where is a build plugin configured?  
**Answer:** `<build><plugins>`.

**2.** Where is a reporting plugin configured?  
**Answer:** `<reporting><plugins>`.

**3.** What XML does a build goal use to bind to a phase?  
**Answer:** `<executions><execution><phase><goals><goal>`.

**4.** What XML does a reporting goal use to be selected?  
**Answer:** `<reportSets><reportSet><reports><report>`.

**5.** Does `mvn package` create an HTML site by default?  
**Answer:** No.

**6.** Which component does Site Plugin use to parse Markdown?  
**Answer:** Apache Doxia.

**7.** What does `src/site/site.xml` control?  
**Answer:** The site's skin/menu/navigation.

**8.** Does `menu ref="reports"` automatically run report plugins?  
**Answer:** No; it links to already generated reports.

**9.** What does `javadoc:jar` create?  
**Answer:** A classified Javadoc artifact.

**10.** What does the Javadoc reporting goal create?  
**Answer:** API HTML pages in the site.

**11.** Does Surefire `report-only` run JUnit tests?  
**Answer:** No, it reads XML results.

**12.** How do you prevent Surefire HTML from reporting stale data?  
**Answer:** Clean build with `mvn clean verify site`, and inspect logs/XML.

**13.** Is `mvn deploy` the same as `mvn site:deploy`?  
**Answer:** No; one publishes Maven artifacts, and the other publishes the website.

**14.** Why do we need `reportSets`?  
**Answer:** To select only needed reports and avoid extra reports or unintended aggregate runs.

**15.** Is a reporting plugin a runtime dependency of the app?  
**Answer:** No.

**16.** When should multi-module projects check staging?  
**Answer:** Before publishing, when verifying that parent-child links work properly.

**17.** Does an existing HTML report prove that tests PASSED on the current commit?  
**Answer:** No; you must confirm a fresh XML/run.

**18.** Is a successfully rendered website automatically safe to publish?  
**Answer:** Not yet; security/content/link review is required.

## 15. Checklist Before Publishing the Website

- [ ] Plugin versions are compatible with Maven 3/JDK 17 and pinned.
- [ ] `<build>` and `<reporting>` are properly distinguished.
- [ ] Build goal `javadoc:jar` has an execution if the artifact is needed.
- [ ] Javadoc report is in `reportSets` if website API docs are needed.
- [ ] Project Info reports select items that have useful data.
- [ ] Surefire runner runs before Surefire `report-only` when fresh reports are wanted.
- [ ] Markdown files are placed properly under `src/site/markdown`.
- [ ] Site descriptor has appropriate menus and HTML links.
- [ ] `mvn clean verify site` has been executed.
- [ ] Test count, XML, and Surefire HTML from the same run have been checked.
- [ ] `-javadoc.jar` and `target/site/apidocs` have been checked separately.
- [ ] `target/site/index.html` has been viewed in a browser.
- [ ] Links/assets/encoding have no errors.
- [ ] For multi-module projects, staging/aggregate reports have been verified.
- [ ] Artifact repository deployment and website deployment are separated.
- [ ] Sensitive information has been reviewed before going public.
- [ ] Website is published only with approval and a clear destination.

## 16. Official References

1. [Apache Maven — Guide to Configuring Plug-ins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html).
2. [Apache Maven — POM Reference / Reporting](https://maven.apache.org/pom.html).
3. [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html).
4. [Maven Site Plugin 3.22.0 — Overview](https://maven.apache.org/plugins-archives/maven-site-plugin-3.22.0/).
5. [Maven Site Plugin — Creating Content](https://maven.apache.org/plugins/maven-site-plugin/examples/creating-content.html).
6. [Maven Site Plugin — Site Descriptor](https://maven.apache.org/plugins/maven-site-plugin/examples/sitedescriptor.html).
7. [Maven Site Plugin — Configuring Reports](https://maven.apache.org/plugins/maven-site-plugin/examples/configuring-reports.html).
8. [Maven Site Plugin — Usage and Site Staging](https://maven.apache.org/plugins/maven-site-plugin/usage.html).
9. [Maven Javadoc Plugin 3.12.0 — Usage](https://maven.apache.org/plugins/maven-javadoc-plugin/usage.html).
10. [Maven Javadoc Plugin — `javadoc:jar`](https://maven.apache.org/plugins/maven-javadoc-plugin/jar-mojo.html).
11. [Project Info Reports Plugin 3.9.0](https://maven.apache.org/plugins/maven-project-info-reports-plugin/).
12. [Maven Surefire Plugin](https://maven.apache.org/surefire/maven-surefire-plugin/).
13. [Maven Surefire Report Plugin](https://maven.apache.org/surefire/maven-surefire-report-plugin/).

**Key takeaway:** A **build plugin** produces artifacts and runs goals according to the build lifecycle; a **reporting plugin** generates reports that Site Plugin integrates into the website; **Doxia** converts documentation sources into HTML. A Javadoc JAR differs from a Javadoc website, and a Surefire HTML report does not guarantee that the test runner just executed. Separately verify **build outputs, report freshness, and site content** before publishing.
