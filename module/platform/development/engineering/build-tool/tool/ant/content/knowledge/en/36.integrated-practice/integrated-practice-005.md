# Practice: Generating JUnit Platform Reports and Measuring Coverage with External Tools in Apache Ant

## 1. Objectives

Apache Ant can compile Java sources, invoke external programs, and gather output files into defined directories. However, **Ant does not natively generate source code coverage data**. To know both which tests passed/failed and which parts of the code were executed by tests, we combine:

- **JUnit Platform Console**: discovers and runs JUnit Jupiter tests, outputting **JUnit XML** for developers and CI platforms to parse results.
- **JaCoCo Java agent**: attaches to the test JVM to record binary execution data into `jacoco.exec`.
- **JaCoCo CLI**: reads `jacoco.exec` alongside classfiles and sourcefiles to produce **HTML, XML, and CSV coverage reports**.
- **Apache Ant**: sequences targets, manages classpaths and paths, and turns test outcomes into CI exit codes.

When complete, a single command generates both sets of reports:

```bash
ant -f build.xml clean verify
```

| Output Group | Example | Contents |
|---|---|---|
| **Test result reports** | `artifacts/reports/junit/TEST-*.xml` | Which test cases ran, passed, failed, duration, and errors. |
| **Coverage report** | `artifacts/coverage/html/index.html` | Executed vs. missed code by package, class, and source line. |
| **Machine-readable coverage** | `artifacts/coverage/jacoco.xml` | JaCoCo counters for CI dashboards and quality tools. |
| **Intermediate data** | `artifacts/coverage/jacoco.exec` | Agent-collected execution data used to generate reports. |

**Passing tests do not imply high coverage; high coverage does not prove assertions are correct.** These two observations complement each other. Since this exercise focuses on orchestrating tools in Ant, tool libraries and versions must be explicitly supplied rather than assuming Ant ships with JaCoCo preinstalled.

```text
Sources + JUnit tests + Version-pinned tool JARs
                        |
                        v
                Ant compile-main
                        |
                        v
                Ant compile-tests
                        |
                        v
             JVM running JUnit Platform
             (with JaCoCo Java agent)
                 /             \
                v               v
         JUnit XML          jacoco.exec
                                |
                                v
                  JaCoCo CLI + .class + .java
                                |
                                v
                     Coverage HTML/XML/CSV
                                |
                                v
                Ant verify checks exit code
```

## 2. Environment and Required JARs

This example uses **JDK 17**, **Apache Ant 1.10.x** supporting `<javac release="17">`, **JUnit Platform Console Standalone 1.10.2**, and **JaCoCo 0.8.12**. These are pinned illustrative versions for reproducing the exercise; before adopting them in a new project, check which JDK, Ant, JUnit, and JaCoCo versions your organization supports rather than treating these as the latest releases.

Maven coordinates:

```text
org.junit.platform:junit-platform-console-standalone:1.10.2
org.jacoco:org.jacoco.agent:0.8.12:runtime
org.jacoco:org.jacoco.cli:0.8.12:nodeps
```

Place downloaded files at:

```text
tools/
├── junit/
│   └── junit-platform-console-standalone-1.10.2.jar
└── jacoco/
    ├── org.jacoco.agent-0.8.12-runtime.jar
    └── org.jacoco.cli-0.8.12-nodeps.jar
```

These JARs can be retrieved from Maven Central. On systems with Bash and `curl`, the following commands create the exact structure above:

```bash
mkdir -p tools/junit tools/jacoco

curl -fL --retry 3 \
  -o tools/junit/junit-platform-console-standalone-1.10.2.jar \
  https://repo.maven.apache.org/maven2/org/junit/platform/junit-platform-console-standalone/1.10.2/junit-platform-console-standalone-1.10.2.jar

curl -fL --retry 3 \
  -o tools/jacoco/org.jacoco.agent-0.8.12-runtime.jar \
  https://repo.maven.apache.org/maven2/org/jacoco/org.jacoco.agent/0.8.12/org.jacoco.agent-0.8.12-runtime.jar

curl -fL --retry 3 \
  -o tools/jacoco/org.jacoco.cli-0.8.12-nodeps.jar \
  https://repo.maven.apache.org/maven2/org/jacoco/org.jacoco.cli/0.8.12/org.jacoco.cli-0.8.12-nodeps.jar
```

Download commands are only manual preparation steps. In real CI, use a trusted dependency repository, lock versions, and **verify checksums** before execution; avoid fetching artifacts tagged `latest`. The JaCoCo **agent** instruments execution inside the JVM, while the JaCoCo **CLI** generates reports from collected data. Neither JAR can substitute for the other.

## 3. Project Structure and JUnit Jupiter Tests

Initial file tree:

```text
ant-junit-coverage/
├── build.xml
├── .gitignore
├── tools/
│   ├── junit/junit-platform-console-standalone-1.10.2.jar
│   └── jacoco/
│       ├── org.jacoco.agent-0.8.12-runtime.jar
│       └── org.jacoco.cli-0.8.12-nodeps.jar
└── src/
    ├── main/java/example/DiscountCalculator.java
    └── test/java/example/DiscountCalculatorTest.java
```

File `src/main/java/example/DiscountCalculator.java`:

```java
package example;

public final class DiscountCalculator {
    private DiscountCalculator() {
    }

    public static int finalPrice(int price, boolean member) {
        if (member) {
            return price * 90 / 100;
        }
        return price;
    }
}
```

The method has two branches: member customers receive a discount, while regular customers pay the original price. We can observe **branch coverage** by testing both cases.

File `src/test/java/example/DiscountCalculatorTest.java`:

```java
package example;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class DiscountCalculatorTest {

    @Test
    void appliesDiscountToMember() {
        assertEquals(90, DiscountCalculator.finalPrice(100, true));
    }

    @Test
    void keepsPriceForRegularCustomer() {
        assertEquals(100, DiscountCalculator.finalPrice(100, false));
    }
}
```

This is **JUnit Jupiter** (`org.junit.jupiter.api`) running on JUnit Platform. The Console Standalone JAR provides the API, engine, and launcher needed for this example. Do not use Ant's traditional `<junit>` task expecting it to run JUnit 5 by default: that task is primarily designed for older JUnit mechanisms. Ant also offers `<junitlauncher>` for JUnit Platform in newer versions, but this lesson uses **ConsoleLauncher as an external tool** to clearly show how Ant passes classpaths, reporting flags, and the JaCoCo agent.

Create `.gitignore`:

```gitignore
/build/
/artifacts/
```

`build/` holds compiled classes; `artifacts/` holds job-generated reports. Never commit regenerable outputs to the repository. `tools/` holds pre-provisioned tool inputs; project policy determines whether CI downloads them on demand or stores them in an internal artifact/dependency store.

## 4. Writing the Complete `build.xml`

Targets are structured so that **even when a test assertion fails, JaCoCo still gets a chance to generate reports** before Ant returns an error to CI. Example file:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="ant-junit-coverage" default="verify" basedir=".">

    <!-- Sources and tool JARs -->
    <property name="src.main.dir" location="src/main/java"/>
    <property name="src.test.dir" location="src/test/java"/>
    <property name="junit.console.jar"
              location="tools/junit/junit-platform-console-standalone-1.10.2.jar"/>
    <property name="jacoco.agent.jar"
              location="tools/jacoco/org.jacoco.agent-0.8.12-runtime.jar"/>
    <property name="jacoco.cli.jar"
              location="tools/jacoco/org.jacoco.cli-0.8.12-nodeps.jar"/>

    <!-- Intermediate class files -->
    <property name="build.dir" location="build"/>
    <property name="classes.dir" location="${build.dir}/classes"/>
    <property name="test.classes.dir" location="${build.dir}/test-classes"/>

    <!-- Reports for CI upload/archival -->
    <property name="artifacts.dir" location="artifacts"/>
    <property name="junit.reports.dir"
              location="${artifacts.dir}/reports/junit"/>
    <property name="coverage.dir" location="${artifacts.dir}/coverage"/>
    <property name="jacoco.exec.file"
              location="${coverage.dir}/jacoco.exec"/>
    <property name="coverage.html.dir"
              location="${coverage.dir}/html"/>
    <property name="coverage.xml.file"
              location="${coverage.dir}/jacoco.xml"/>
    <property name="coverage.csv.file"
              location="${coverage.dir}/jacoco.csv"/>

    <!-- Check dependencies before compiling. -->
    <target name="check-tools">
        <available file="${junit.console.jar}" type="file"
                   property="junit.console.exists"/>
        <available file="${jacoco.agent.jar}" type="file"
                   property="jacoco.agent.exists"/>
        <available file="${jacoco.cli.jar}" type="file"
                   property="jacoco.cli.exists"/>
        <fail unless="junit.console.exists"
              message="Missing JUnit Platform Console Standalone JAR"/>
        <fail unless="jacoco.agent.exists"
              message="Missing JaCoCo runtime agent JAR"/>
        <fail unless="jacoco.cli.exists"
              message="Missing JaCoCo CLI nodeps JAR"/>
    </target>

    <target name="prepare" depends="check-tools">
        <mkdir dir="${classes.dir}"/>
        <mkdir dir="${test.classes.dir}"/>
        <mkdir dir="${junit.reports.dir}"/>
        <mkdir dir="${coverage.html.dir}"/>
    </target>

    <target name="compile-main" depends="prepare">
        <javac srcdir="${src.main.dir}"
               destdir="${classes.dir}"
               release="17"
               encoding="UTF-8"
               debug="true"
               debuglevel="lines,source"
               includeantruntime="false"/>
    </target>

    <target name="compile-tests" depends="compile-main">
        <javac srcdir="${src.test.dir}"
               destdir="${test.classes.dir}"
               release="17"
               encoding="UTF-8"
               includeantruntime="false">
            <classpath>
                <pathelement location="${classes.dir}"/>
                <pathelement location="${junit.console.jar}"/>
            </classpath>
        </javac>
    </target>

    <!-- Run JUnit Platform in a forked JVM with JaCoCo agent. -->
    <target name="run-tests" depends="compile-tests">
        <java classname="org.junit.platform.console.ConsoleLauncher"
              fork="true"
              failonerror="false"
              resultproperty="tests.exit.code">

            <jvmarg
                value="-javaagent:${jacoco.agent.jar}=destfile=${jacoco.exec.file},append=false"/>

            <classpath>
                <pathelement location="${junit.console.jar}"/>
                <pathelement location="${classes.dir}"/>
                <pathelement location="${test.classes.dir}"/>
            </classpath>

            <arg value="execute"/>
            <arg value="--scan-class-path"/>
            <arg value="--fail-if-no-tests"/>
            <arg value="--reports-dir"/>
            <arg file="${junit.reports.dir}"/>
        </java>
    </target>

    <!-- Use CLI to convert jacoco.exec into readable reports. -->
    <target name="coverage-report" depends="run-tests">
        <available file="${jacoco.exec.file}" type="file"
                   property="jacoco.exec.exists"/>
        <fail unless="jacoco.exec.exists"
              message="Missing jacoco.exec: check test JVM/agent status"/>

        <java jar="${jacoco.cli.jar}"
              fork="true"
              failonerror="true">
            <arg value="report"/>
            <arg file="${jacoco.exec.file}"/>
            <arg value="--classfiles"/>
            <arg file="${classes.dir}"/>
            <arg value="--sourcefiles"/>
            <arg file="${src.main.dir}"/>
            <arg value="--html"/>
            <arg file="${coverage.html.dir}"/>
            <arg value="--xml"/>
            <arg file="${coverage.xml.file}"/>
            <arg value="--csv"/>
            <arg file="${coverage.csv.file}"/>
        </java>
    </target>

    <!-- Failing tests => report error to CI after attempting report generation. -->
    <target name="verify" depends="coverage-report">
        <condition property="tests.passed">
            <equals arg1="${tests.exit.code}" arg2="0"/>
        </condition>
        <fail unless="tests.passed"
              message="JUnit Platform failed or no tests were found"/>
        <echo message="JUnit XML: ${junit.reports.dir}"/>
        <echo message="Coverage HTML: ${coverage.html.dir}/index.html"/>
    </target>

    <target name="clean">
        <delete dir="${build.dir}"/>
        <delete dir="${artifacts.dir}"/>
    </target>
</project>
```

The example intentionally uses `location` for paths and separate `<arg>` elements. Ant handles OS-specific Java classpath formatting automatically instead of manually joining `;` on Windows or `:` on Linux/macOS. Every output path derives from `basedir`; no developer machine directories are hardcoded.

### 4.1. Compiling Main and Test Code Requires Different Classpaths

The production source `DiscountCalculator.java` has no JUnit dependency, so `compile-main` needs only the JDK. `compile-tests` needs both application classes and JUnit APIs to compile imports such as `org.junit.jupiter.api.Test`. Because the Console Standalone JAR includes JUnit APIs, it is placed on the test classpath.

`debug="true"` and `debuglevel="lines,source"` instruct the compiler to embed line-number information into class files. This allows JaCoCo to map bytecode back to source lines and highlight line coverage in HTML reports. If classes are compiled without line info, instruction metrics may still appear, while HTML source line highlighting will not render as expected.

### 4.2. Why Must the Test JVM Be Forked?

JaCoCo collects coverage using a **Java instrumentation agent**, loaded by the JVM via:

```text
-javaagent:<path-to-agent.jar>=destfile=<path-to-jacoco.exec>,append=false
```

The `run-tests` target sets `fork="true"` so the test JVM starts with its own agent. Attaching the agent only to Ant's process while tests run in a separate JVM would mean collected data does not reflect the program under test.

The `destfile` parameter specifies where `jacoco.exec` is written. `append=false` avoids mixing data from the current run with older runs; `clean verify` also deletes all prior reports before regenerating them. `jacoco.exec` is **binary data**, not XML or HTML. JaCoCo normally flushes the file when the JVM exits normally; if the process is killed or crashes, the report data may be incomplete.

### 4.3. How Does JUnit Platform Generate Test Reports?

ConsoleLauncher arguments:

```text
execute
--scan-class-path
--fail-if-no-tests
--reports-dir <path>
```

`execute` is the test execution subcommand in this ConsoleLauncher version. `--scan-class-path` discovers test classes on the classpath. `--fail-if-no-tests` prevents a pipeline from turning green when zero tests were discovered. `--reports-dir` sets the output directory for XML test reports.

XML files typically follow the pattern `TEST-*.xml`; exact filenames depend on the engine/listener and version, so CI should configure an appropriate glob. If the launcher discovers no tests due to wrong package names, classpath, or test engine, fix the root cause instead of treating "0 tests, 0 failures" as success.

Because `<java>` uses `resultproperty="tests.exit.code"` and `failonerror="false"`, Ant **captures the exit code** without halting immediately on assertion failures. Subsequent dependent targets can still generate coverage reports. Finally, `verify` compares the exit code to `0` and calls `<fail>` if tests failed, ensuring CI status is never hidden.

### 4.4. JaCoCo CLI Needs More Than `jacoco.exec`

`jacoco.exec` holds execution probes only; the CLI must read classfiles to determine which classes, methods, lines, and branches were covered. Equivalent command:

```text
java -jar org.jacoco.cli-0.8.12-nodeps.jar report jacoco.exec
     --classfiles build/classes
     --sourcefiles src/main/java
     --html artifacts/coverage/html
     --xml artifacts/coverage/jacoco.xml
     --csv artifacts/coverage/jacoco.csv
```

| Argument | Effect |
|---|---|
| `report jacoco.exec` | Analyzes execution data from the agent. |
| `--classfiles build/classes` | Supplies **application** bytecode matching the test run. |
| `--sourcefiles src/main/java` | Supplies source code to display line-level coverage. |
| `--html ...` | Generates web report containing `index.html`. |
| `--xml ...` | Generates machine-readable report for CI/dashboard integration. |
| `--csv ...` | Generates tabular metrics in CSV format. |

We intentionally **omit** `build/test-classes` from `--classfiles`, because the goal is measuring coverage of application code, not counting test classes in the denominator. In a real multi-module setup, pass the corresponding application class outputs. If classfiles differ from the bytecode that actually executed, results become unreliable.

## 5. Running the Practice and Locating Reports

From the repository root:

```bash
ant -version
java -version
ant -f build.xml clean verify
```

After a normal run, you will find:

```text
build/
├── classes/example/DiscountCalculator.class
└── test-classes/example/DiscountCalculatorTest.class

artifacts/
├── reports/junit/
│   └── TEST-*.xml                  # actual filename depends on engine/listener
└── coverage/
    ├── jacoco.exec
    ├── jacoco.xml
    ├── jacoco.csv
    └── html/
        ├── index.html
        └── ...
```

Open `artifacts/coverage/html/index.html` in a browser to drill down from overview to package, class, and source line. Inspect `artifacts/reports/junit/TEST-*.xml` in an editor or import it into CI to view test counts, durations, and failures. Do not confuse JUnit XML with `jacoco.xml`: they are **two different schemas** consumed by different tools.

### 5.1. Testing a Failing Test Case

Temporarily change an assertion:

```java
@Test
void appliesDiscountToMember() {
    assertEquals(95, DiscountCalculator.finalPrice(100, true));
}
```

Then re-run `ant -f build.xml clean verify`. The actual result is `90`, so the test fails. With the chosen target design:

1. JUnit Platform reports a failure and attempts to write XML.
2. `run-tests` stores the non-zero exit code in a property instead of aborting right away.
3. `coverage-report` attempts to produce JaCoCo HTML/XML from agent data.
4. `verify` then returns an error to Ant/CI, ensuring the job reports failure accurately.

Restore the assertion to `90` after observing. If an error occurs before the test JVM runs—such as a missing JAR, compiler error, or agent startup failure—`jacoco.exec` or XML files may not exist. Never assume every failure produces both reports; Ant/CI logs remain the primary diagnostic source in those cases.

## 6. Measuring Branch Coverage Rather Than Only Checking Test PASS

`DiscountCalculator.finalPrice` contains an `if (member)` branch with true and false outcomes. The two initial tests exercise both paths. Temporarily remove `keepsPriceForRegularCustomer`, keeping only the member test, and run:

```bash
ant -f build.xml clean verify
```

JUnit still reports PASS because the remaining test succeeds, yet the regular-customer branch was never executed. The HTML coverage page highlights the uncovered code region. Restore the second test, run a clean build again, and compare counters.

Common JaCoCo metrics:

| Counter | What Is Measured | Meaning |
|---|---|---|
| **INSTRUCTION** | Executed vs. missed bytecode instructions | Shows execution coverage at JVM bytecode level. |
| **LINE** | Source lines linked to executed/missed instructions | Helps locate lines never reached by tests. |
| **BRANCH** | Decision branches taken/missed | An `if` statement may execute, yet only follow one path. |
| **METHOD** | Methods invoked or never invoked | Quickly reveals unexercised methods. |
| **CLASS** | Classes executed/not executed | Coverage at class granularity. |
| **COMPLEXITY** | Cyclomatic complexity and covered portion per JaCoCo's model | Highlights logic-heavy areas needing thorough testing. |

Suppose a **hypothetical** `jacoco.xml` snippet contains the counter:

```xml
<counter type="LINE" missed="2" covered="6"/>
```

The corresponding ratio is:

```text
covered / (covered + missed) * 100
       = 6 / (6 + 2) * 100
       = 75%
```

These numbers illustrate the formula only, **not an exact prediction of coverage for the Java example**. The compiler, bytecode structure, and JaCoCo's counter calculations determine actual figures. Do not compute coverage manually by counting text lines in Java files.

**100% line coverage does not guarantee 100% branch coverage.** A line containing a conditional can execute without traversing both true and false outcomes. Even 100% across all counters does not prove business logic is correct: tests might still lack boundary assertions, exception checks, or concurrency cases.

## 7. Keeping Class Versions and Coverage Data Consistent

The JaCoCo agent instruments the exact classes loaded by the JVM. When generating reports, the CLI reads classfiles to map probes, lines, and branches. If you **modify sources and recompile classes after running tests but before generating the report**, `jacoco.exec` may no longer match the new bytecode.

Safe workflow for a single build run:

```text
clean old outputs
      |
      v
compile sources and tests
      |
      v
run tests with JaCoCo agent
      |
      v
read exact classfiles that were executed to generate report
      |
      v
check test gate and save artifacts from the same run
```

With multiple modules, point to each module's matching classfiles; when merging multiple `.exec` files, manage versions, processes, and merge steps carefully. In this example, `append=false` combined with `clean` prevents old data from skewing metrics.

JaCoCo only observes **JVMs attached to the agent**. If a test launches the application on another server JVM or spawns a child process running code under test, the ConsoleLauncher JVM's agent does not automatically track code in that external process. To measure a server, instrument the server process itself and design corresponding data collection.

## 8. Publishing Reports in CI/CD

In pipelines, archive JUnit XML and JaCoCo reports as artifacts even when tests fail. Below is an example GitHub Actions workflow snippet assuming the repository or an earlier step already provisioned the three JARs into `tools/`:

```yaml
name: Ant JUnit Platform Coverage

on:
  push:
  pull_request:

jobs:
  coverage:
    runs-on: ubuntu-latest

    steps:
      - name: Checkout source
        uses: actions/checkout@v4

      - name: Set up JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'

      - name: Install Ant
        run: |
          sudo apt-get update
          sudo apt-get install -y ant

      # A separate provisioning step must place the 3 pinned JARs
      # into tools/ before the Ant step below.

      - name: Run JUnit and generate coverage
        run: ant -f build.xml clean verify

      - name: Save JUnit and coverage reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: junit-jacoco-${{ github.run_id }}-${{ github.run_attempt }}
          path: |
            artifacts/reports/junit/
            artifacts/coverage/
          if-no-files-found: warn
          retention-days: 14
```

`always()` lets the job **attempt artifact upload** even if the earlier Ant step failed. This does not falsely mark a failing test job as successful. However, if the runner is killed, runs out of disk space, or fails before creating files, reports may still be absent. Artifact names include run ID and attempt to distinguish runs; multi-OS/JDK matrices should append matrix labels accordingly.

The workflow snippet uses Ubuntu and assumes tool JARs exist at the expected paths; in real usage, add a download and checksum verification step tailored to your project. Never set `continue-on-error: true` on the test step just to keep CI green.

**Uploading files does not automatically mean CI parses the metrics.** CI needs a JUnit XML publisher reading `artifacts/reports/junit/TEST-*.xml`, and a JaCoCo/XML coverage importer if you want coverage displayed in dashboards. Both sharing ".xml" extensions does not make `jacoco.xml` a JUnit XML file.

Example GitLab CI job artifact configuration:

```yaml
artifacts:
  when: always
  paths:
    - artifacts/reports/junit/
    - artifacts/coverage/
  reports:
    junit: artifacts/reports/junit/TEST-*.xml
  expire_in: 14 days
```

In Jenkins, the `junit` step can parse `artifacts/reports/junit/TEST-*.xml`; `archiveArtifacts` saves JaCoCo HTML/XML, and an appropriate coverage plugin can analyze `jacoco.xml`. Exact coverage import configurations depend on installed plugin versions.

## 9. Should Coverage Thresholds Be Enforced?

**Measuring** coverage and **failing the build below a threshold** are two separate concerns. The Ant example above produces metrics without enforcing a gate such as 80% branch coverage. You can add a coverage checker or JaCoCo Ant tasks if the project truly needs a quality gate; threshold choices should be justified.

When defining a quality gate, decide:

- Measure the entire repository or only newly changed code?
- Gate on instruction, line, branch, or multiple counters?
- Should generated/bootstrap files be excluded because they contain no testable logic?
- Is there a minimum test count? Is a missing `jacoco.exec` handled explicitly?
- Do policies differ between failing tests and low coverage?

Never adopt an arbitrary percentage as a universal standard across all products. **Assertion quality and tested business scenarios** are the true goals; coverage is a diagnostic signal highlighting unexercised code paths.

## 10. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `ClassNotFoundException: org.junit.platform.console.ConsoleLauncher` | Missing Console Standalone JAR or wrong classpath | Check `junit.console.jar`. |
| No tests discovered | Wrong classpath, package, engine, or build has no tests | Check `test-classes`, `--scan-class-path`, and `--fail-if-no-tests`. |
| Tests fail to compile on `org.junit.jupiter.api` | JUnit API omitted from `compile-test` classpath | Add Console Standalone JAR to test `<javac>`. |
| JVM fails on `-javaagent` | Wrongly used CLI JAR, missing agent, or incompatible version | Use `org.jacoco.agent-...-runtime.jar`. |
| Missing `jacoco.exec` | Agent not attached to test JVM, process killed, or wrong path | Check `fork="true"`, `<jvmarg>`, and `destfile`. |
| JUnit XML present but coverage is 0 | Agent did not instrument test JVM or wrong classfiles selected | Attach agent to test JVM and match classfiles to executed bytecode. |
| HTML does not highlight source lines | Classes compiled without debug line info or wrong `--sourcefiles` | Compile with debug info and verify source path. |
| Coverage reports mismatched classes | Classfiles come from a different commit/compile pass | Run `clean verify`; do not alter bytecode between test and report. |
| Tests fail with no coverage report | Ant halted at test execution step | Capture exit code with `resultproperty`; fail after report target. |
| Build passes with 0 tests | Missing zero-test detection | Use `--fail-if-no-tests` and inspect discovery. |
| CI saves XML files without displaying results | Artifacts uploaded without parser configured | Configure separate JUnit and JaCoCo publishers. |
| JaCoCo cannot read bytecode | JaCoCo version too old for Java bytecode target | Upgrade JaCoCo to match the toolchain. |

A critical mistake is running tests and then **recompiling sources before generating coverage**: JUnit XML might still look fine, yet JaCoCo's mapping no longer matches the instrumented classes. Another mistake is passing `build/test-classes` to `--classfiles`, causing the report to measure test code alongside application code.

## 11. Consolidation Exercises

1. Create the two Java files from Section 3 and place the three tool JARs in the proper directories.
2. Run `ant -f build.xml clean verify`. Open both the JUnit XML and JaCoCo HTML reports to distinguish test status from coverage metrics.
3. Temporarily remove the regular-customer test, run a clean build, and inspect branch coverage. Then restore the test.
4. Change an expected value in a test to an incorrect result and re-run. Verify JUnit XML records a failure and `verify` fails after JaCoCo attempts to generate reports.
5. Create a situation where the launcher discovers zero tests to observe `--fail-if-no-tests`; fix the classpath/discovery instead of accepting a zero-test run.
6. Upload both XML and HTML outputs in CI with an upload step running even after test failure; distinguish **archiving reports** from **publishing test and coverage results to the CI UI**.

Through this exercise, learners master the chain of responsibilities: **JUnit Platform executes tests and outputs JUnit XML; the JaCoCo agent records execution data; the JaCoCo CLI builds coverage reports; Ant orchestrates execution, preserves paths, and returns accurate pass/fail status to CI**. This forms a foundation for scaling to multi-module projects, multi-JDK test matrices, and well-reasoned quality gates.
