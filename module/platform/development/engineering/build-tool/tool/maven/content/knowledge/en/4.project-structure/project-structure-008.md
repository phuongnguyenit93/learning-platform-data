# Report Directories and Attached Artifacts in a Maven Project

## 1. Objectives and Concepts to Distinguish

After running Maven, a Java project often produces many files outside the source directories: `.class` files, JARs/WARs, test reports, coverage data, Javadoc documentation, and additional archives. Understanding the locations and roles of these files helps learners interpret build outputs, configure CI, and distribute libraries properly.

There are **three distinct categories of outputs**:

1. **Main build artifact**: the deliverable defined by `<packaging>` in `pom.xml`, such as `my-lib-1.0.0.jar` for `packaging=jar` or a WAR for `packaging=war`. This is the file Maven treats as the project's primary artifact.
2. **Reports**: inspection/diagnostic outputs such as Surefire XML, Failsafe XML, JaCoCo HTML/XML, and reporting sites in `target/site/`. They are meant for humans or tools to read and **do not automatically become Maven artifacts that get published**.
3. **Attached artifacts (Maven secondary artifacts)**: **additional files attached to the same project by plugins during the build**, such as `my-lib-1.0.0-sources.jar`, `my-lib-1.0.0-javadoc.jar`, and `my-lib-1.0.0-tests.jar`. These files can be installed or deployed alongside the main artifact when running the appropriate lifecycle.

Another concept is **CI artifacts**: files or directories retained after a job by GitHub Actions, GitLab CI, Jenkins, etc. (for example, zipped test reports). A CI artifact is a storage/exchange mechanism of the CI system. It is **different** from a Maven attached artifact, even though the same file can be both produced by Maven and uploaded by CI.

The paths in the sections below are **common defaults** for standard Maven projects; actual results depend on `pom.xml`, packaging type, plugins, custom configuration, and which phases ran.

## 2. The `target/` Directory Tree After a Build

By default, the `${project.build.directory}` property points to `<project-dir>/target`. Build outputs are placed beneath it. Here is an illustration for a JAR project that runs unit tests and configures additional plugins appropriately:

~~~text
my-lib/
├── pom.xml
├── src/
│   ├── main/java/
│   └── test/java/
└── target/                         # Default build directory (generated)
    ├── classes/                    # .class files and resources after compile
    ├── test-classes/               # .class files and resources after testCompile
    ├── generated-sources/          # Present if a plugin generates code
    ├── generated-test-sources/     # Present if a plugin generates test code
    ├── maven-status/               # Metadata used by some plugins
    ├── surefire-reports/           # Unit test results (if Surefire runs tests)
    │   ├── TEST-org.example.CalculatorTest.xml
    │   └── org.example.CalculatorTest.txt
    ├── failsafe-reports/           # Only when Failsafe is configured and executed
    │   ├── TEST-org.example.CalculatorIT.xml
    │   └── failsafe-summary.xml
    ├── jacoco.exec                 # Coverage data, if JaCoCo agent runs
    ├── site/                       # Present only when running corresponding report/site goals
    │   ├── index.html              # For example, after site generation
    │   └── jacoco/
    │       ├── index.html
    │       └── jacoco.xml
    ├── my-lib-1.0.0.jar            # Main artifact (jar packaging)
    ├── my-lib-1.0.0-sources.jar    # Attached artifact if Source Plugin creates/attaches it
    ├── my-lib-1.0.0-javadoc.jar    # Attached artifact if Javadoc Plugin creates/attaches it
    └── my-lib-1.0.0-tests.jar      # Attached artifact if JAR Plugin creates test-jar
~~~

**Not every run produces every item in this tree.** For instance, `mvn package` on a basic JAR project normally generates the main JAR and compile/test directories; `target/site/`, `failsafe-reports/`, `jacoco.exec`, or `-sources`/`-javadoc` JARs will not appear unless the corresponding plugin/goal is triggered.

| Path | What does it contain? | When is it generated? |
| --- | --- | --- |
| `target/classes/` | Application bytecode and resources. | After `compile`, when sources/resources exist to process. |
| `target/test-classes/` | Test bytecode and resources. | After `test-compile` with test source code. |
| `target/surefire-reports/` | Surefire unit test reports in text/XML formats; filenames depend on tests. | Surefire runs in the `test` phase and produces reports. |
| `target/failsafe-reports/` | Integration test reports and `failsafe-summary.xml`. | Failsafe is configured and executes its related goals. |
| `target/site/` | HTML site and various plugin reports. | Running `site` or goals/reports configured to output here. |
| `target/site/jacoco/` | HTML/XML/CSV coverage reports. | JaCoCo report goal runs with appropriate execution data. |
| `target/*.jar` or `*.war` | Main artifact and sometimes attached artifacts. | `package` phase and corresponding packaging plugins. |

Multi-module Maven builds have a **separate `target/` for each submodule**. Do not assume all reports always sit in the parent POM's `target/`. When generating aggregate reports, the location is dictated by the plugin/module executing the aggregation task.

## 3. Determining Output Directories in the POM

Maven POMs expose commonly used properties and expressions:

- `${project.basedir}`: root directory of the module whose POM is being evaluated.
- `${project.build.directory}`: build output location, defaulting to `target` under the module.
- `${project.build.outputDirectory}`: location for main classes/resources, defaulting to `target/classes`.
- `${project.build.testOutputDirectory}`: location for test classes/resources, defaulting to `target/test-classes`.
- `${project.build.finalName}`: base filename of the packaged deliverable (typically `artifactId-version`, without extension).
- `${project.reporting.outputDirectory}`: reports/website directory, defaulting to `target/site`.

These can be configured in `pom.xml`, for example:

~~~xml
<build>
    <directory>target</directory>
    <finalName>my-lib-custom</finalName>
</build>
<reporting>
    <outputDirectory>${project.build.directory}/site</outputDirectory>
</reporting>
~~~

This XML is a **configuration snippet placed inside `<project>`**, not a standalone POM. Changing `finalName` can rename the JAR file on disk; **artifact coordinates in a repository still rely on** `groupId`, `artifactId`, `version`, `packaging/type`, and `classifier`. Do not infer Maven coordinates solely from a filename inside `target/`.

You can inspect the actual values resolved by Maven:

~~~bash
mvn help:evaluate -Dexpression=project.build.directory -q -DforceStdout
mvn help:evaluate -Dexpression=project.reporting.outputDirectory -q -DforceStdout
mvn help:effective-pom
~~~

`help:evaluate` requires the Maven Help Plugin; on the first run it may need to download the plugin. `help:effective-pom` merges configuration from the current POM, parent, profiles, and defaults; it is useful for discovering whether a plugin altered a report path. In multi-module projects, check the right module and active profiles.

## 4. Unit Test Reports: Surefire

The Maven Surefire Plugin is normally bound to the `test` phase of a JAR project in the default lifecycle. When unit tests exist and execute, Surefire writes files in:

~~~text
target/surefire-reports/
├── TEST-org.example.CalculatorTest.xml
└── org.example.CalculatorTest.txt
~~~

- `TEST-*.xml`: test suite details, test/failed/skipped counts, duration, and failure info; CI systems commonly parse this standard JUnit-compatible XML report format.
- `*.txt`: a human-friendly summary for terminal/IDE inspection.
- Exact report files may vary depending on test engine, output redirection settings, and execution mode.

Common commands:

~~~bash
mvn -B -ntp test
mvn -B -ntp clean test
~~~

`test` runs the lifecycle up to the `test` phase; `clean test` first removes prior build outputs and then re-runs tests. If there are no tests, tests are skipped, or Surefire does not run, the expected report files may **not exist**. Merely seeing `target/surefire-reports/` exist does not prove all project tests passed; inspect its contents and the build exit code.

**HTML reports are not a mandatory default output of `mvn test`.** The Maven Surefire Report Plugin can convert XML data into HTML/website reports, typically placed in `target/site/` when running the appropriate goal/report. Distinguish **Surefire running tests** from **Surefire Report formatting results**.

## 5. Integration Test Reports: Failsafe

The Maven Failsafe Plugin is used for integration tests, differing from Surefire in purpose and phase handling. Typically:

- `failsafe:integration-test` executes integration tests in the `integration-test` phase.
- `failsafe:verify` evaluates results in the `verify` phase.
- The `pre-integration-test` and `post-integration-test` phases can be used to set up and tear down the integration test environment.

When configured, Failsafe outputs XML/text reports in:

~~~text
target/failsafe-reports/
├── TEST-org.example.DatabaseIT.xml
├── org.example.DatabaseIT.txt
└── failsafe-summary.xml
~~~

Run:

~~~bash
mvn -B -ntp verify
~~~

Use `verify` rather than stopping at `integration-test` when the full setup → test → teardown → verify cycle must run. **Failsafe does not run by default** simply because a project runs `mvn verify`: you must configure the plugin and appropriate goal bindings.

Example integration-test plugin snippet (placed inside `<build><plugins>...` of the POM):

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-failsafe-plugin</artifactId>
    <version>3.5.2</version>
    <executions>
        <execution>
            <goals>
                <goal>integration-test</goal>
                <goal>verify</goal>
            </goals>
        </execution>
    </executions>
</plugin>
~~~

Adding this snippet brings Failsafe into the build lifecycle for matching tests (common conventions: `*IT.java`, `IT*.java`, `*ITCase.java`). The plugin snippet **does not replace writing integration tests** and does not automatically provision databases or external services.

## 6. Site Reports, Javadoc, and Code Coverage

### 6.1. Site/Reporting: `target/site/`

Maven provides a **site lifecycle** and a `<reporting>` section in the POM. When running `mvn site` with properly configured plugins, `target/site/` can contain `index.html` alongside project reports. Which reports appear—dependencies, plugins, tests, coverage—depends on which reporting plugins are enabled.

~~~bash
mvn -B -ntp site
~~~

Distinguish clearly:

- `mvn site` generates the reporting website (depending on plugin configuration and dependency availability).
- `mvn package` packages the application/library.
- `mvn deploy` uploads the project's artifacts to an **artifact repository** when access is configured.
- `mvn site-deploy` is a separate operation used to publish the generated site if configured; it is not equivalent to deploying Maven artifacts.

**Do not assume `target/site/` holds every kind of report**: Surefire/Failsafe test XMLs reside in their own directories by default.

### 6.2. JaCoCo: `target/site/jacoco/`

JaCoCo is a plugin that measures code execution during tests. When an agent collects execution data and the `jacoco:report` goal executes, common locations are:

~~~text
target/
├── jacoco.exec             # Execution data (binary)
└── site/
    └── jacoco/
        ├── index.html      # HTML report
        ├── jacoco.xml      # For analysis tools/CI
        └── jacoco.csv      # CSV format data
~~~

`jacoco:prepare-agent` prepares the Java agent; tests must actually run to collect coverage data. `jacoco:report` reads collected data and generates the reports. An example plugin configuration:

~~~xml
<plugin>
    <groupId>org.jacoco</groupId>
    <artifactId>jacoco-maven-plugin</artifactId>
    <version>0.8.13</version>
    <executions>
        <execution>
            <goals>
                <goal>prepare-agent</goal>
            </goals>
        </execution>
        <execution>
            <id>report</id>
            <phase>verify</phase>
            <goals>
                <goal>report</goal>
            </goals>
        </execution>
    </executions>
</plugin>
~~~

The version in the example is a specific released version for learning; in real projects, select a team-supported version. Test runner plugins may set JVM arguments (`argLine`); if customized, coordinate properly so the JaCoCo agent is not overwritten. Coverage reports reflect only tests that actually ran and do not by themselves prove code is bug-free.

### 6.3. Javadoc

`maven-javadoc-plugin` can generate HTML API documentation (typically under `target/reports/apidocs` or a directory decided by plugin/reporting configuration), and the `javadoc:jar` goal packages Javadoc into a **secondary artifact with classifier `javadoc`**. HTML under `target/site/` and `-javadoc.jar` serve two purposes: browsing docs on a site and distributing docs alongside a library.

Javadoc output locations vary by goal and invocation; check `outputDirectory`/`reportOutputDirectory` settings rather than guessing one path for every plugin.

## 7. What Are Attached Artifacts? Coordinates and Classifiers

Maven manages artifacts by core parts: `groupId`, `artifactId`, `version`, `extension/type`, and optional `classifier`. A **classifier** distinguishes multiple deliverables produced from the same project and version.

Suppose a library POM declares:

~~~xml
<groupId>org.example</groupId>
<artifactId>my-lib</artifactId>
<version>1.0.0</version>
<packaging>jar</packaging>
~~~

Files that may appear under `target/`:

| File | Role | Classifier |
| --- | --- | --- |
| `my-lib-1.0.0.jar` | Main artifact containing main classes/resources. | None |
| `my-lib-1.0.0-sources.jar` | Attached artifact containing source code. | `sources` |
| `my-lib-1.0.0-javadoc.jar` | Attached artifact containing Javadoc API docs. | `javadoc` |
| `my-lib-1.0.0-tests.jar` | Attached artifact containing test classes/resources. | `tests` |
| `my-lib-1.0.0-dist.zip` | A secondary assembly if produced with classifier `dist`. | `dist` |

**Having a filename suffix is not enough to prove an artifact is attached.** Maven requires a plugin goal to actively invoke project attachment, commonly controlled via `attach=true`. A `.jar` or `.zip` dropped into `target/` by a script without being attached **will not automatically be treated by Maven Install/Deploy Plugin as a secondary artifact**.

Plugins commonly doing this:

- **Maven Source Plugin**: goal `source:jar-no-fork`, creates `-sources.jar` and attaches it with classifier `sources` by default.
- **Maven Javadoc Plugin**: goal `javadoc:jar` creates `-javadoc.jar` and can attach it with classifier `javadoc`.
- **Maven JAR Plugin**: goal `jar:test-jar` creates `-tests.jar`, defaulting to classifier `tests`.
- **Maven Assembly Plugin** (when configured): can produce custom archives or packages with classifiers, depending on the assembly descriptor and `attach` setting.

Important constraint: multiple artifacts sharing **identical full coordinates** (same groupId/artifactId/version/type/classifier) conflict during install/deploy; each secondary artifact should have a distinct classifier and/or extension.

## 8. Runnable Java 17 Example: Test Reports + Main JAR + Sources JAR

The following example produces observable outputs rather than assuming directories already exist. Project layout:

~~~text
reports-and-artifacts/
├── pom.xml
└── src/
    ├── main/
    │   └── java/org/example/Greeting.java
    └── test/
        └── java/org/example/GreetingTest.java
~~~

Complete `pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example</groupId>
    <artifactId>reports-and-artifacts</artifactId>
    <version>1.0.0</version>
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
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-source-plugin</artifactId>
                <version>3.4.0</version>
                <executions>
                    <execution>
                        <id>attach-sources</id>
                        <phase>package</phase>
                        <goals>
                            <goal>jar-no-fork</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
~~~

File `src/main/java/org/example/Greeting.java`:

~~~java
package org.example;

/** A small Java class used to inspect Maven build outputs. */
public final class Greeting {
    private Greeting() {
    }

    /** Creates a Vietnamese greeting for the given name. */
    public static String hello(String name) {
        return "Xin chào, " + name + "!";
    }

    public static void main(String[] args) {
        System.out.println(hello("Maven"));
    }
}
~~~

File `src/test/java/org/example/GreetingTest.java`:

~~~java
package org.example;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class GreetingTest {
    @Test
    void returnsExpectedGreeting() {
        assertEquals("Xin chào, Maven!", Greeting.hello("Maven"));
    }
}
~~~

Using JDK 17+ and a compatible Maven installation, run from the root directory:

~~~bash
mvn -B -ntp clean verify
java -cp target/reports-and-artifacts-1.0.0.jar org.example.Greeting
~~~

**Exact stdout of the `java` command** (the preceding Maven command produces its own logs, omitted from this output block):

~~~text
Xin chào, Maven!
~~~

After a successful build:

~~~text
target/
├── classes/org/example/Greeting.class
├── test-classes/org/example/GreetingTest.class
├── surefire-reports/
│   ├── TEST-org.example.GreetingTest.xml
│   └── org.example.GreetingTest.txt
├── reports-and-artifacts-1.0.0.jar
└── reports-and-artifacts-1.0.0-sources.jar
~~~

Other files produced by the compiler/resources/plugins may also appear; the tree lists **only the core outputs**. `maven-source-plugin` with the `jar-no-fork` goal runs in the `package` phase and attaches the source JAR by default. `mvn verify` passes through `package`, creating both the main JAR and source JAR, but **does not automatically install them into the local repository**.

You can inspect the JARs directly using the JDK tool:

~~~bash
jar tf target/reports-and-artifacts-1.0.0.jar
jar tf target/reports-and-artifacts-1.0.0-sources.jar
~~~

Inspecting the results:

- The main JAR contains `org/example/Greeting.class`; it does not include `GreetingTest.class` by default.
- The source JAR contains `org/example/Greeting.java`; that is source code, not compiled bytecode.
- The XML in `surefire-reports/` confirms `GreetingTest` ran; read its contents if you need to check test/failure counts.
- Running `java -cp ... org.example.Greeting` works because the class has a `main` method; the example JAR declares no `Main-Class`, so do not assume `java -jar` works.

## 9. Attaching Javadoc JARs and Test JARs When Truly Needed

### 9.1. Javadoc JAR

When publishing a library for other developers to consume, source and Javadoc JARs allow IDEs to display source code and API documentation. You can add the following plugin to `<build><plugins>` in the POM from section 8:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-javadoc-plugin</artifactId>
    <version>3.11.2</version>
    <executions>
        <execution>
            <id>attach-javadocs</id>
            <phase>package</phase>
            <goals>
                <goal>jar</goal>
            </goals>
        </execution>
    </executions>
</plugin>
~~~

After running `mvn clean package`, if Javadoc generation succeeds, you will normally see:

~~~text
target/reports-and-artifacts-1.0.0-javadoc.jar
~~~

Javadoc success also depends on source code, JDK, doclint rules, and plugin parameters. Having `-javadoc.jar` **does not mean** a site has been published to a web server.

### 9.2. Test JAR

Some teams need to share test utilities or test fixtures across modules. Add the Maven JAR Plugin configuration:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-jar-plugin</artifactId>
    <version>3.4.2</version>
    <executions>
        <execution>
            <id>attach-tests</id>
            <phase>package</phase>
            <goals>
                <goal>test-jar</goal>
            </goals>
        </execution>
    </executions>
</plugin>
~~~

When compiled tests exist and the goal succeeds, the result is normally:

~~~text
target/reports-and-artifacts-1.0.0-tests.jar
~~~

Another project can declare a dependency on this test JAR as follows:

~~~xml
<dependency>
    <groupId>org.example</groupId>
    <artifactId>reports-and-artifacts</artifactId>
    <version>1.0.0</version>
    <type>test-jar</type>
    <classifier>tests</classifier>
    <scope>test</scope>
</dependency>
~~~

For this dependency to resolve on another machine or project, the test JAR must be installed/deployed to a repository accessible to the consuming project. **A test JAR does not automatically pull the publishing project's `test`-scoped dependencies into the consuming project**; the consumer must declare any required test frameworks and dependencies as needed. Consider creating a separate `test-fixtures` module if sharing substantial test logic or resources.

## 10. From `target/` to Local/Remote Repositories: `package`, `install`, `deploy`

There are three distinct milestones:

~~~text
mvn package
  └─ target/my-lib-1.0.0.jar
     target/my-lib-1.0.0-sources.jar (if created + attached)
          |
          v
mvn install
  └─ ~/.m2/repository/org/example/my-lib/1.0.0/
        my-lib-1.0.0.pom
        my-lib-1.0.0.jar
        my-lib-1.0.0-sources.jar (if attached)
          |
          v
mvn deploy
  └─ Configured and authorized remote artifact repository
     (Maven coordinates with deploy plugin to upload artifacts)
~~~

- **`package`**: builds the deliverable and attached artifacts from plugins in the current build.
- **`install`**: installs the main artifact, POM, and plugin-attached artifacts into the local Maven repository.
- **`deploy`**: distributes them to a remote repository when `distributionManagement` and credentials are properly configured.
- **`target/` is build output**; **`~/.m2/repository/` is the local artifact repository**. Do not confuse the two, and do not commit the contents of either to Git.
- **XML/HTML reports are not normally installed or deployed alongside artifacts.** If reports must be distributed via Maven's mechanism, an explicit packaging/attach step is needed; if only CI inspection is needed, CI artifact upload is a separate option.

If `-sources.jar` was generated but the user only ran `mvn package`, that **does not prove** the artifact exists in the remote repository. Conversely, running `mvn install` will not create `sources.jar` unless a plugin/goal created and attached it beforehand.

## 11. CI: Saving Reports and Build Deliverables After Each Run

CI typically involves two separate actions:

1. **Running Maven** to compile/test/package and return an exit code; the job may fail when tests fail.
2. **Storing build outputs** on the CI system so team members can download them or inspect reports, even when tests fail (if the pipeline is configured accordingly).

Illustrative GitHub Actions workflow snippet (placed inside a job that already checks out code, sets up a JDK, and has a valid Maven project):

~~~yaml
- name: Verify
  run: ./mvnw -B -ntp clean verify

- name: Upload test reports
  if: always()
  uses: actions/upload-artifact@v4
  with:
    name: surefire-xml
    path: target/surefire-reports/*.xml
    if-no-files-found: warn

- name: Upload build JARs
  if: success()
  uses: actions/upload-artifact@v4
  with:
    name: build-jars
    path: target/*.jar
    if-no-files-found: warn
~~~

This is an **illustrative steps snippet**, assuming `./mvnw` is committed and executable on a Linux runner; if the project uses `mvn` instead of the Wrapper, adjust per team convention. `if: always()` lets the report upload step run even after a test failure; the upload step still requires valid runner conditions and matching files. `path` must be adjusted for modules in multi-module projects, e.g., `module-a/target/surefire-reports/*.xml`.

**Important:** `actions/upload-artifact` stores files in GitHub Actions' artifact storage; it does not replace `mvn deploy`, does not register coordinates in Maven Central or an internal repository, and does not turn test XMLs into Maven attached artifacts.

This example uploads raw XMLs because many CI systems parse them directly. If your CI provides a "Publish JUnit test results" feature, configure it to read `TEST-*.xml` directly; do not confuse that with uploading a ZIP full of logs.

## 12. Build Hygiene, Git, and Reproducibility

Contents of `target/` are normally reproducible outputs. A basic `.gitignore` pattern:

~~~gitignore
target/
**/target/
~~~

In multi-module Maven projects, `**/target/` ignores outputs inside submodules. Only track reports or artifacts in Git if there is an explicit team policy; in most projects, **commit `pom.xml`, `src/`, plugin/CI configs, and Maven Wrapper**, and regenerate `target/` in other environments.

Clean and rebuild commands:

~~~bash
mvn clean
mvn -B -ntp clean verify
~~~

`mvn clean` deletes default outputs in the build directory (usually `target/`). This can wipe logs, reports, and JARs from the previous run. If you need to keep reports for comparison, **save or publish them before running clean**.

To control repeatability, pin versions of Maven/Wrapper, JDK, key plugins, and dependencies; avoid relying on local cache state or leftover build files. When running in parallel or across many modules, plugins may write reports in separate directories; never mix reports from different build runs and draw false conclusions.

## 13. Quick Diagnosis of Common Scenarios

| Symptom | Check first | Common reason |
| --- | --- | --- |
| Missing `target/surefire-reports/` | Did `mvn test` run Surefire? Are there matching tests? | No tests, tests skipped, different plugin, or `reportsDirectory` changed. |
| Missing `target/failsafe-reports/` | Does Failsafe declare `integration-test`/`verify` executions? | `mvn verify` does not automatically activate Failsafe unless configured. |
| Missing `target/site/` | Did you run `mvn site` or the appropriate report goal? | `mvn package` does not generate the full website by default. |
| Missing `target/site/jacoco/index.html` | Is JaCoCo agent active, did tests run, and did `report` goal run? | Only `jacoco.exec` exists or `report` hasn't run; tests may not have collected coverage. |
| `-sources.jar` exists, but consumers cannot download it | Was `install`/`deploy` executed and is the repository accessible? | File only exists in `target/`, or was never attached. |
| `-javadoc.jar` not created | Did the plugin goal run, and are there JDK/doclint errors? | Javadoc Plugin not configured, bound to wrong phase, or Javadoc failed. |
| CI reports "no artifact" despite `mvn package` succeeding | Check `path` in upload step and working directory. | CI uploads only files matching the pattern; Maven does not upload automatically. |
| Build fails because two plugins both produce the main JAR | Do the goals have distinct classifiers? | Multiple plugins competing for the main artifact without distinct classifiers. |

**Recommended debug workflow:** inspect `pom.xml` and the effective POM → read logs to see which goals ran → locate the right module's `target/` → inspect XML reports or JARs with appropriate tools → verify `package/install/deploy` phases and CI upload settings. Avoid concluding a "plugin is broken" simply because an expected file is absent from a default path.

## 14. Self-Check Questions

1. **Does a successful `mvn test` necessarily create `target/site/index.html`?** No. Site/HTML reports are a separate task; Surefire normally generates XML/text reports under `target/surefire-reports/` when tests actually execute.
2. **If `target/my-lib-1.0.0-sources.jar` exists, has it been published to a remote repository?** Not necessarily. Verify attachment and `install`/`deploy` execution rather than inferring from a filename on disk.
3. **Can you upload `target/surefire-reports/*.xml` as a CI artifact without attaching them as Maven artifacts?** Yes. That is a CI file-retention feature.
4. **Why do old reports disappear after running `mvn clean`?** The clean lifecycle wipes default build outputs; reports must be saved elsewhere before cleaning if you need them later.
5. **In a multi-module project, where do you find Surefire XMLs?** Typically under `<module>/target/surefire-reports/` for each module that ran tests, unless report paths were customized or aggregated.

## 15. References

- [Apache Maven: POM Reference — build directory, finalName, reporting](https://maven.apache.org/pom.html)
- [Apache Maven Surefire Plugin — XML/text reports](https://maven.apache.org/surefire/maven-surefire-plugin/)
- [Apache Maven Failsafe Plugin — integration test and verify](https://maven.apache.org/surefire/maven-failsafe-plugin/)
- [Apache Maven Source Plugin — source:jar-no-fork](https://maven.apache.org/plugins/maven-source-plugin/jar-no-fork-mojo.html)
- [Apache Maven JAR Plugin — jar:test-jar](https://maven.apache.org/plugins/maven-jar-plugin/test-jar-mojo.html)
- [Apache Maven Install Plugin — main and attached artifacts](https://maven.apache.org/plugins/maven-install-plugin/)
- [JaCoCo Maven Plugin — jacoco:report](https://www.jacoco.org/jacoco/trunk/doc/report-mojo.html)

**Key takeaway:** `target/` stores build outputs; `surefire-reports/`, `failsafe-reports/`, and `site/` hold different categories of reports; attached artifacts like `-sources.jar`/`-javadoc.jar`/`-tests.jar` are secondary deliverables **attached to the Maven project** by plugins; CI artifacts are pipeline file storage. Reading paths, plugins, lifecycle phases, and classifiers accurately enables reliable verification, distribution, and debugging.
