# XML Reports, Log Files, and surefire-reports Locations in Maven

## 1. Why read reports instead of looking only at BUILD SUCCESS?

In a Maven-based Java project, **Maven Surefire Plugin** typically runs unit tests in the `test` phase of the default lifecycle. Beyond terminal output, Surefire writes reports that help humans and CI verify:

- Which tests ran, total test count, and **failure**, **error**, and **skipped** counts.
- Failing class/method names, assertion messages, and stack traces to locate bugs.
- `System.out`/`System.err` lines or test logs captured/redirected per configuration.
- Abnormal JVM fork failures, timeouts, stream breaks, or test process issues.
- Results for the **exact module and exact build run**, especially in a multi-module Maven Reactor.
- Evidence that CI can archive when Maven exits with a non-zero status code.

**Key point:** `BUILD SUCCESS` does not guarantee tests ran if tests were skipped or the plugin discovered none. Nor does a `TEST-*.xml` file on disk prove the **latest run** executed tests, because the file could be left over from an earlier build. Cross-check the Maven command, Surefire config, exit code, and freshly generated reports.

This lesson explains **`target/surefire-reports`, XML/TXT structure, stdout/stderr, and dump files**, accompanied by a runnable Java 17 + JUnit 5 project that generates both PASS reports and an intentional failure.

## 2. Default report path in a Maven project

Run from the directory containing the POM:

```bash
mvn -B clean test
```

For a standard Java module, Surefire writes by default to:

```text
<project-basedir>/target/surefire-reports/
```

The configuration parameter is `reportsDirectory`, defaulting to `${project.build.directory}/surefire-reports`. In most projects, `project.build.directory` is `target`; if the POM changes the build directory or Surefire's `reportsDirectory`, the report location changes accordingly.

Example for a test class named `demo.surefire.ArithmeticTest`:

```text
surefire-report-lab/
├── pom.xml
├── src/
│   ├── main/java/demo/surefire/Arithmetic.java
│   └── test/java/demo/surefire/ArithmeticTest.java
└── target/
    ├── classes/
    ├── test-classes/
    └── surefire-reports/
        ├── TEST-demo.surefire.ArithmeticTest.xml
        └── demo.surefire.ArithmeticTest.txt
```

The `TEST-` prefixed `.xml` file serves **machine readers**; the `.txt` file provides a **human-readable text summary**. If the test prints to stdout and the POM enables redirection, the directory can also contain a `*-output.txt` file.

### 2.1. File types and their uses

| Path / filename | Role | Always present? |
| --- | --- | --- |
| `target/surefire-reports/TEST-*.xml` | XML unit test report; commonly parsed by CI | When Surefire runs and XML reporter is enabled/succeeds |
| `target/surefire-reports/*.txt` | Text summary report per test suite | Usually present when file reporting is enabled |
| `target/surefire-reports/*-output.txt` | Test output redirected to a file | **No**: requires `redirectTestOutputToFile` and actual output |
| `target/surefire-reports/*.dump` | Surefire diagnostic data in special situations | Not on every build |
| `target/surefire-reports/*.dumpstream` | Abnormal test-process communication stream data | Not on every build |
| `target/failsafe-reports/` | Failsafe integration test reports | Only when Failsafe is configured and runs |
| `target/site/` or separate HTML reports | Aggregated HTML report from site/report plugin | Does not appear automatically from `mvn test` alone |
| Maven/CI console log | Full Maven build log including compiler/test/plugins | Captured by terminal/CI, not `TEST-*.xml` |

Do not confuse `target/test-classes` with `target/surefire-reports`: the former holds **compiled test classes**, while the latter holds **execution results**.

## 3. Lifecycle order: reports appear only when Surefire runs

For a `jar` project with standard default lifecycle bindings:

```text
process-resources       → resources:resources
compile                 → compiler:compile
process-test-resources  → resources:testResources
test-compile            → compiler:testCompile
test                    → surefire:test  → surefire-reports
package                 → jar:jar
verify                  → configured verification goals
```

Implications for finding reports:

- `mvn test` runs phases prior to `test` and typically executes `surefire:test`.
- `mvn verify` passes through `test`; whether Failsafe/integration tests also run depends on the POM.
- `mvn test-compile` only compiles tests, **not a confirmation that tests ran**.
- `mvn compiler:testCompile` only invokes the test-compile goal directly, without running Surefire.
- `mvn surefire:test` invokes the goal directly without automatically running prior phases; if classes or resources are missing, it may fail differently.
- `mvn clean test` clears old outputs before running, making it easy to attribute reports to the current run.

**Distinguish pre-test failures:** if Maven Compiler Plugin fails at `compile` or `test-compile`, Surefire never runs and no new XML is written. Read the compiler error instead of looking for an ungenerated report file.

## 4. XML: what does a TEST-*.xml file contain?

Surefire XML reports typically follow JUnit-style XML structure. Filenames include the test suite/class; contents hold the summary and test cases.

The sample below **illustrates the structure** for a test class with three cases where one fails, rather than verbatim output from a specific JDK/Surefire version:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<testsuite name="demo.surefire.ArithmeticTest"
           tests="3" errors="0" failures="1"
           skipped="0" time="0.025">
    <testcase name="sumsNumbers"
              classname="demo.surefire.ArithmeticTest"
              time="0.004"/>
    <testcase name="rejectsZeroDivisor"
              classname="demo.surefire.ArithmeticTest"
              time="0.006"/>
    <testcase name="failsOnlyWhenRequested"
              classname="demo.surefire.ArithmeticTest"
              time="0.015">
        <failure type="org.opentest4j.AssertionFailedError"
                 message="Intentional failure for report practice">
            Example stack trace text
        </failure>
    </testcase>
</testsuite>
```

This is sample XML for learning; actual timings and messages are determined by the test runtime, and `Example stack trace text` is **not** a stack trace captured from a real Maven run.

### 4.1. Meaning of key attributes and elements

| Field | Practical definition | How to check |
| --- | --- | --- |
| `tests` | Total test cases reported in the suite | Must match the intended test set |
| `failures` | Tests failing due to assertions or test conditions | Inspect `<failure>`, expected/actual |
| `errors` | Exceptions or errors outside normal assertion failures | Inspect `<error>`, root cause |
| `skipped` | Test cases skipped by the framework/provider | Do not count as passed |
| `time` | Duration reported by plugin, usually in seconds | Hint for slowness, not a benchmark |
| `testsuite` `name` | Suite/class name | Verify right module/class |
| `testcase` `name` | Case/method name | Locate corresponding test code |
| `classname` | Class containing the test case | Helpful when multiple suites share names |
| `<failure>` | Message, assertion type, stack trace | Inspect where assertion failed |
| `<error>` | Unexpected runtime error, stack trace | Inspect environment and code |
| `<skipped>` | Skip details, if recorded by provider | Investigate why the case did not run |
| `<system-out>`/`<system-err>` | Captured console output when recorded in report | Aids debugging; protect sensitive data |
| `<properties>` | Selected test runtime properties if written by plugin | May contain sensitive details |

Intuitive formula for a simple suite: `passed = tests - failures - errors - skipped`. However, if Surefire runs **rerun failing tests**, reports add flaky/rerun elements or provider-specific conventions requiring a schema-aware parser. Never blindly add numbers across complex retry runs.

### 4.2. Distinguishing failure, error, and skipped

A **Failure** is typically a failed assertion:

```java
assertEquals(10, 2 + 3);
```

This snippet is an **example of a failing Java assertion**, not the main runnable test of the lesson. The test engine may record `AssertionFailedError` inside `<failure>`.

An **Error** is typically a non-assertion fault, such as code throwing `NullPointerException` during setup, execution, or teardown:

```java
String text = null;
System.out.println(text.length());
```

This is also illustrative and throws at runtime. How a specific exception is classified can vary by engine/provider and version.

**Skipped** can stem from `@Disabled`, assumptions, conditions, or runner-specific mechanisms; XML may record `<skipped/>`. Do not confuse a skipped case with **an entire test goal skipped** via `-DskipTests`: when the goal itself is skipped, no fresh per-case reports are written.

## 5. TXT reports are not the full Maven build log

Alongside the XML, Surefire typically creates a text file:

```text
target/surefire-reports/demo.surefire.ArithmeticTest.txt
```

It may contain a summary like:

```text
Tests run: 3, Failures: 0, Errors: 0, Skipped: 0, Time elapsed: ... s
```

This is a **display template**, not fixed verbatim output. `reportFormat` accepts `brief` or `plain` for text files; Surefire 3.2.5 defaults to `brief`.

**TXT** is convenient to open quickly for test names and failures; **XML** is meant for CI/JUnit result parsers. The Maven console log additionally contains artifact downloads, compiler activity, phases, plugin versions, POM errors, and information not necessarily present in TXT files.

When reporting a bug, include **suite/case name + XML failure/error + file path + build command**, rather than pasting only a console snippet without report artifacts.

## 6. Where do test `System.out` and `System.err` go?

A test may print:

```java
System.out.println("DEMO_STDOUT_MARKER");
System.err.println("DEMO_STDERR_MARKER");
```

How Surefire handles those lines depends on configuration, provider, and forking:

- They may print to the terminal.
- They may be captured in XML (`system-out`/`system-err` elements).
- With redirect enabled, stdout goes to `<testName>-output.txt`.
- SLF4J/Log4j/Logback logging also depends on backends, appenders, and framework configuration; it does not necessarily follow the exact same path as `System.out`.
- JVM fork crashes can truncate output or send it to diagnostic dump files.

Surefire 3.2.5 documents the parameter:

```xml
<redirectTestOutputToFile>true</redirectTestOutputToFile>
```

Goal documentation explains that when true, **unit test stdout** is redirected to a file in `reportsDirectory` following `testName-output.txt`. The matching user property is `maven.test.redirectTestOutputToFile`.

Command example:

```bash
mvn -B -Dmaven.test.redirectTestOutputToFile=true clean test
```

By **default**, `redirectTestOutputToFile=false`, so do not expect `*-output.txt` on every build. Even with redirect enabled, do not claim that file contains the **entire** Maven log, XML stack traces, and all logging framework messages.

## 7. `.dump`, `.dumpstream` files, and JVM fork failures

A normal assertion failure **does not usually produce a dump**. Files like `*.dump` and `*.dumpstream` appear when Surefire encounters communication failures with the forked JVM, corrupted streams, unexpected process termination, or special diagnostic events.

**Illustrative** filename templates, not guaranteed across every version:

```text
target/surefire-reports/<timestamp>-jvmRun1.dump
target/surefire-reports/<timestamp>-jvmRun1.dumpstream
```

How to handle them:

1. Read the **Maven console error** and exit code first.
2. Check which dump files were actually generated; never guess timestamps or filenames.
3. Check whether `TEST-*.xml` exists or is incomplete; crashes can occur before reports finish writing.
4. Check Java/JDK, `forkCount`, memory/timeouts, native libraries, process kills, and any `System.exit` calls.
5. If the JVM crashes at the native layer, files like `hs_err_pid*.log` may appear in the working directory or `-XX:ErrorFile` path, **not inside Surefire's XML/TXT reports**.

The absence of dump files does not mean Surefire had no problem: a compilation failure prior to `test` also produces no Surefire dumps.

**Security:** dumps and stack traces can contain paths, tokens, hostnames, or business data. Share only within authorized scopes with proper retention and permissions.

## 8. Key Surefire 3.2.5 configuration parameters

| Parameter | Default / purpose | User property if published by plugin |
| --- | --- | --- |
| `reportsDirectory` | `${project.build.directory}/surefire-reports` | Prefer POM configuration when changing location |
| `useFile` | `true`; writes file reports instead of console-only reporting | `surefire.useFile` |
| `reportFormat` | `brief`; supports `plain` for **TXT** (does not select XML format) | `surefire.reportFormat` |
| `printSummary` | `true`; prints console summary | `surefire.printSummary` |
| `redirectTestOutputToFile` | `false`; `true` creates `*-output.txt` | `maven.test.redirectTestOutputToFile` |
| `reportNameSuffix` | Empty; appends suffix to XML/TXT/output filenames | `surefire.reportNameSuffix` |
| `trimStackTrace` | `false` in 3.2.5; trims stack traces in reports when enabled | `trimStackTrace` |
| `rerunFailingTestsCount` | `0`; retries failing tests per Surefire rules | `surefire.rerunFailingTestsCount` |
| `failIfNoTests` | `false` in 3.2.5; `true` fails when zero tests exist | `failIfNoTests` |
| `failIfNoSpecifiedTests` | `true`; fails when `-Dtest` matches nothing | `surefire.failIfNoSpecifiedTests` |

Values are from **Surefire 3.2.5** documentation; do not assume they stay identical across all later plugin versions.

### 8.1. Changing the report directory

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>3.2.5</version>
    <configuration>
        <reportsDirectory>${project.build.directory}/unit-test-results</reportsDirectory>
    </configuration>
</plugin>
```

This is a **POM snippet**, not a complete file. If applied, CI must collect reports from `target/unit-test-results` instead of default `target/surefire-reports`.

### 8.2. reportNameSuffix changes filenames

```xml
<reportNameSuffix>unit</reportNameSuffix>
```

Can produce filenames such as:

```text
TEST-demo.surefire.ArithmeticTest-unit.xml
demo.surefire.ArithmeticTest-unit.txt
```

A `TEST-*.xml` glob still matches, while hardcoded paths to a fixed filename can break.

### 8.3. printSummary vs. reportFormat

`printSummary` controls the console summary; `reportFormat` adjusts TXT formatting; `redirectTestOutputToFile` handles test stdout; `reportsDirectory` picks the output folder. **None of these is a "make tests pass" button.**

The `disableXmlReport` parameter is deprecated in Surefire 3.x; if XML reports are missing, fix the reporter configuration and version rather than toggling a legacy flag blindly.

## 9. Runnable Java 17, Maven, and JUnit Jupiter example

We will create a project with **4 tests across 2 classes**. The default run passes, while passing `-Ddemo.injectFailure=true` makes one test fail intentionally so we can practice reading reports. Afterward, we restore a clean passing state.

### 9.1. File layout

```text
surefire-report-lab/
├── pom.xml
└── src/
    ├── main/java/demo/surefire/Arithmetic.java
    └── test/java/demo/surefire/
        ├── ArithmeticTest.java
        └── OutputTest.java
```

Requires JDK 17+, a Maven compatible with the pinned plugins, and repository access to download the JUnit dependency.

### 9.2. Complete POM

File `surefire-report-lab/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>demo</groupId>
    <artifactId>surefire-report-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
        <demo.injectFailure>false</demo.injectFailure>
    </properties>

    <dependencies>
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
                <version>3.2.5</version>
                <configuration>
                    <reportsDirectory>${project.build.directory}/surefire-reports</reportsDirectory>
                    <useFile>true</useFile>
                    <reportFormat>plain</reportFormat>
                    <printSummary>true</printSummary>
                    <redirectTestOutputToFile>true</redirectTestOutputToFile>
                    <failIfNoTests>true</failIfNoTests>
                    <systemPropertyVariables>
                        <demo.injectFailure>${demo.injectFailure}</demo.injectFailure>
                    </systemPropertyVariables>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Key highlights in this POM:

- `<reportsDirectory>` uses the default path explicitly for clarity.
- `useFile=true` and `reportFormat=plain` enable detailed text reports.
- `redirectTestOutputToFile=true` generates `*-output.txt`.
- `failIfNoTests=true` prevents passing if zero tests run.
- `systemPropertyVariables` passes `demo.injectFailure` into the JVM Surefire uses to run tests. It defaults to `false`; `-Ddemo.injectFailure=true` flips it for a single run.
- Compiler Plugin builds with `--release 17`; JUnit stays in `test` scope and is unnecessary in production runtime.
- Pinned versions keep the example consistent, **not as a claim of the latest releases**.

### 9.3. Production code Arithmetic.java

File `src/main/java/demo/surefire/Arithmetic.java`:

```java
package demo.surefire;

public final class Arithmetic {
    private Arithmetic() {
    }

    public static int add(int a, int b) {
        return Math.addExact(a, b);
    }

    public static int divide(int a, int b) {
        if (b == 0) {
            throw new IllegalArgumentException("divisor must not be zero");
        }
        return a / b;
    }

    public static void main(String[] args) {
        System.out.println("3 + 4 = " + add(3, 4));
    }
}
```

Valid Java 17 program. `Math.addExact` checks for overflow, while inputs 3 and 4 do not overflow. Production code uses neither JUnit nor external runtime libraries.

### 9.4. ArithmeticTest.java: 3 tests and one controllable failure

File `src/test/java/demo/surefire/ArithmeticTest.java`:

```java
package demo.surefire;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;

class ArithmeticTest {
    @Test
    void sumsNumbers() {
        assertEquals(7, Arithmetic.add(3, 4));
    }

    @Test
    void rejectsZeroDivisor() {
        IllegalArgumentException exception = assertThrows(
                IllegalArgumentException.class,
                () -> Arithmetic.divide(12, 0));
        assertEquals("divisor must not be zero", exception.getMessage());
    }

    @Test
    void failsOnlyWhenRequested() {
        boolean requested = Boolean.parseBoolean(
                System.getProperty("demo.injectFailure", "false"));
        assertFalse(requested,
                "Intentional failure for Surefire report practice");
    }
}
```

In a normal Maven run, the property is `false` so all three tests pass. With `-Ddemo.injectFailure=true`, Surefire forwards the value via `systemPropertyVariables` and the third test fails with a clear assertion message. No source edits or extra files needed.

### 9.5. OutputTest.java: a test with stdout and stderr

File `src/test/java/demo/surefire/OutputTest.java`:

```java
package demo.surefire;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class OutputTest {
    @Test
    void printsDiagnosticLines() {
        System.out.println("DEMO_STDOUT_MARKER");
        System.err.println("DEMO_STDERR_MARKER");
        assertEquals("ready", "ready");
    }
}
```

There are **4 tests total**: three in `ArithmeticTest` and one in `OutputTest`. The markers are safe illustrative strings, not passwords or user data.

### 9.6. Running the PASS run and verifying files

From `surefire-report-lab/`:

```bash
mvn -version
mvn -B clean test
```

In a valid environment, Surefire executes **4 tests, 0 failures, 0 errors, 0 skipped**. Expected key files:

```text
target/surefire-reports/
├── TEST-demo.surefire.ArithmeticTest.xml
├── TEST-demo.surefire.OutputTest.xml
├── demo.surefire.ArithmeticTest.txt
├── demo.surefire.OutputTest.txt
└── demo.surefire.OutputTest-output.txt
```

In `ArithmeticTest` XML, expect `tests=3`, `failures=0`, `errors=0`, `skipped=0`. In `OutputTest` XML, expect `tests=1` with all error/skip counts at 0.

`demo.surefire.OutputTest-output.txt` shows `DEMO_STDOUT_MARKER` when redirection works; check how stderr is captured in your specific runtime. A normal run should produce no dump files.

Run the production class standalone:

```bash
java -cp target/classes demo.surefire.Arithmetic
```

**Exact stdout of this Java command:**

```text
3 + 4 = 7
```

`java -cp ...` does not run Surefire and produces no new test reports.

### 9.7. Intentionally triggering one failure and reading the XML

Run:

```bash
mvn -B -Ddemo.injectFailure=true clean test
```

This is an **intentionally failing exercise**. Expectations:

- `ArithmeticTest`: 3 tests, **1 failure** from `failsOnlyWhenRequested`.
- `OutputTest`: 1 test passes.
- Entire project: **4 tests, 1 failure, 0 errors, 0 skipped**.
- Maven exits with a non-zero code and prints `BUILD FAILURE` due to the assertion failure.
- Surefire still writes XML/TXT files for the executed suites even when the build fails.

Open:

```text
target/surefire-reports/TEST-demo.surefire.ArithmeticTest.xml
target/surefire-reports/demo.surefire.ArithmeticTest.txt
```

Find `<testcase name="failsOnlyWhenRequested" ...>` and `<failure>` to view the message, exception type, stack trace, and failing file/method. The `...` ellipses in this sentence summarize text, **not literal full XML**.

Do not mistake this for a Maven compiler or repository config error: the failure is designed for practicing report reading.

### 9.8. Restoring the PASS state

After the experiment, run **without the failure-injecting flag**:

```bash
mvn -B clean verify
```

`clean` clears old reports, the POM resets `demo.injectFailure=false`, and all 4 tests should pass. Verify the fresh reports and exit code; never claim a fix just by deleting an error file.

## 10. Inspecting reports from the command line

### 10.1. Linux/macOS

```bash
# List existing files
find target/surefire-reports -maxdepth 1 -type f -print

# View text reports
cat target/surefire-reports/*.txt

# Search for stdout marker
grep -R "DEMO_STDOUT_MARKER" target/surefire-reports

# Quickly spot failures or errors
grep -n "failure\|error" target/surefire-reports/TEST-*.xml
```

`grep` only matches strings; for exact test counts, use an XML parser. `grep` returning exit code 1 when no match is found does not mean the Maven build failed.

### 10.2. Windows PowerShell

```powershell
Get-ChildItem -LiteralPath target\surefire-reports -File
Get-Content -LiteralPath target\surefire-reports\demo.surefire.ArithmeticTest.txt

Get-ChildItem -Path target\surefire-reports -Filter 'TEST-*.xml' -File |
    ForEach-Object {
        [xml]$xml = Get-Content -LiteralPath $_.FullName -Raw
        [PSCustomObject]@{
            Suite    = [string]$xml.testsuite.name
            Tests    = [int]$xml.testsuite.tests
            Failures = [int]$xml.testsuite.failures
            Errors   = [int]$xml.testsuite.errors
            Skipped  = [int]$xml.testsuite.skipped
        }
    }
```

`[xml]` uses .NET's XML parser to read attributes rather than parsing raw text. This assumes standard XML with a `testsuite` root; if a provider/report version uses namespaces or a `testsuites` wrapper, adjust the parser.

To find the marker:

```powershell
Get-ChildItem -Path target\surefire-reports -File |
    Select-String -Pattern 'DEMO_STDOUT_MARKER'
```

Do not print entire sensitive reports to public CI consoles.

### 10.3. Python 3 script to summarize XML stats

A zero-dependency summary script saved as `report_summary.py` next to `pom.xml` for practice:

```python
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

directory = (
    Path(sys.argv[1])
    if len(sys.argv) > 1
    else Path("target/surefire-reports")
)
files = sorted(directory.glob("TEST-*.xml"))
if not files:
    print(f"NO REPORTS in {directory}")
    sys.exit(2)

totals = {"tests": 0, "failures": 0, "errors": 0, "skipped": 0}

for file in files:
    root = ET.parse(file).getroot()
    suites = [root] if root.tag == "testsuite" else root.findall("testsuite")
    for suite in suites:
        counts = {
            key: int(suite.get(key, "0"))
            for key in totals
        }
        for key, value in counts.items():
            totals[key] += value
        print(f"{suite.get('name')}: {counts}")

print("TOTAL:", totals)
if totals["failures"] or totals["errors"]:
    sys.exit(1)
```

Usage:

```bash
python3 report_summary.py target/surefire-reports
```

After the PASS run in the demo, the expected last line is:

```text
TOTAL: {'tests': 4, 'failures': 0, 'errors': 0, 'skipped': 0}
```

Two earlier lines summarize each suite. On Windows, use `python` instead of `python3` if the launcher registers that name.

**Limitation:** this is a learning utility for standard XML, not a general validator for reruns/flaky tests, complex XML namespaces, or stale artifacts. Production CI should use an officially supported, battle-tested JUnit XML parser.

## 11. HTML reports are not generated by Surefire's test goal by default

**Surefire Plugin** runs tests and produces XML and TXT. **Surefire Report Plugin** is a separate plugin that reads `TEST-*.xml` to render HTML reports:

```bash
mvn -B clean test
mvn org.apache.maven.plugins:maven-surefire-report-plugin:3.2.5:report-only
```

`report-only` **does not rerun tests**; it reads existing results. Verify that the Surefire Report Plugin version exists and matches your Maven/JDK/repository; never assume one plugin's version works for another just because their names look similar.

Depending on plugin version and standalone vs. site invocation, HTML files may appear under `target/reports` or `target/site`. Consult the goal documentation and `outputDirectory` for your exact plugin version rather than hardcoding a generic path.

If HTML is needed even when tests fail, configure report generation in a conditional stage while still preserving XML reports; never skip XML collection just because HTML was not built.

**CI machines** typically ingest JUnit XML for trends; **human readers** use TXT/HTML for convenience. Each serves a distinct purpose.

## 12. Multi-module Maven Reactor: each module keeps its own reports

Suppose:

```text
project-root/
├── pom.xml
├── core/pom.xml
├── service/pom.xml
└── web/pom.xml
```

Command:

```bash
mvn -B clean verify
```

can produce:

```text
core/target/surefire-reports/TEST-*.xml
service/target/surefire-reports/TEST-*.xml
web/target/surefire-reports/TEST-*.xml
```

A `packaging=pom` root **may have no reports** because it has no test classes. Do not treat a missing `target/surefire-reports` at the root as an error when child modules with tests ran properly.

When running:

```bash
mvn -pl :service -am test
```

`-am` brings required upstream modules into the reactor, and those modules may run their own tests too. Verify **which module** a report belongs to; test counts in `core` are not `service`'s test counts.

In parallel `-T` builds, console output from different modules interleaves; per-basedir reports are far more reliable for isolating a failing suite. Never configure multiple modules to write into the same absolute directory without avoiding filename collisions and file contention.

## 13. Surefire vs. Failsafe: unit tests vs. integration tests

- **Surefire Plugin:** typically runs unit tests in the `test` phase, writing to `target/surefire-reports` by default.
- **Failsafe Plugin:** typically runs integration tests via `integration-test` and `verify` goals once executions are declared, writing to `target/failsafe-reports` by default.

Example **additional POM fragment**, not part of the runnable example in Section 9:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-failsafe-plugin</artifactId>
    <version>3.2.5</version>
    <executions>
        <execution>
            <goals>
                <goal>integration-test</goal>
                <goal>verify</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

Without `maven-failsafe-plugin` and integration tests in the POM, `mvn verify` **will not generate `failsafe-reports` automatically**. If CI aggregates both groups, collect both directory paths and check whether any tests ran twice across the two plugins.

## 14. CI: collect reports even when Maven returns a non-zero exit code

A proper pipeline must:

1. Run tests **without skips**, recording Maven/JDK versions, exact command, and exit code.
2. Collect all fresh XML files from selected modules.
3. Have CI publish them via an official JUnit XML parser.
4. Save TXT, output logs, and dumps if any — **even when the job fails**.
5. Ensure reports from different runs are never mixed.
6. Enforce access controls and retention because reports can hold sensitive data.

Example **globs** for artifact collection (not direct shell commands):

```text
**/target/surefire-reports/TEST-*.xml
**/target/surefire-reports/*.txt
**/target/surefire-reports/*.dump
**/target/surefire-reports/*.dumpstream
**/target/failsafe-reports/TEST-*.xml
```

If a project overrides `reportsDirectory`, these globs **must be updated**. If a job only archives artifacts on success, failing test runs lose the exact evidence needed for debugging.

For CI requiring unit tests, check **non-zero test counts** and valid parseable XML. Surefire `failIfNoTests=true` helps, though not every module needs tests (e.g., parent POMs). Scope the policy per module rather than enforcing it blindly across the parent.

### 14.1. Stale test reports can turn CI falsely green or red

Scenario:

- Yesterday `OldTest` failed and left `TEST-demo.OldTest.xml`.
- Today only a subset ran with `-Dtest=NewTest`, without `clean`.
- CI uploads all `target/surefire-reports/*.xml`, including the stale file.

The pipeline can report results that do not match the current run. The fix is to **clean outputs properly before testing** and collect XML per job/run without mixing stale artifacts. If earlier reports must be preserved before cleaning, archive them in CI before clearing the workspace.

Running a final `mvn -B clean verify` after the failure experiment is a clean way to confirm all current reports belong to a passing run.

### 14.2. Do not leak sensitive data in test logs

XML can record Java system properties; test stdout, error messages, or dumps can print credentials, internal paths, hostnames, or real customer data. Avoid logging secrets, never publish reports publicly, and enforce strict retention/ACLs.

Enable Maven `-X` only when needed for debugging, because debug logs are verbose and expose environment configuration. Never pass tokens or passwords on the CLI unprotected, and never share unreviewed report files.

## 15. When XML or TXT is missing, in what order should you investigate?

| Symptom | Likely cause | Verification step |
| --- | --- | --- |
| `target/surefire-reports` does not exist | Tests never ran, were skipped, or path changed | Check Maven command, POM `reportsDirectory`, phase logs |
| Compiler fails before tests | Surefire never executed | Read compiler error instead of hunting for XML |
| `BUILD SUCCESS` with zero test cases | No tests discovered or tests skipped | Check naming patterns, `failIfNoTests`, skip flags |
| TXT exists without XML | XML reporter disabled/altered | Inspect Surefire report configuration |
| XML exists without TXT | Reporter/`useFile` config differs from default | Inspect `useFile`, version, file output |
| Missing `*-output.txt` | Redirection disabled or test printed no stdout | Check `redirectTestOutputToFile` and test code |
| Unfamiliar XML filenames | `reportNameSuffix`, provider, class name | List directory contents, search `TEST-*.xml` |
| Yesterday's failing XML still present | Workspace/cache not cleaned | Run `mvn clean test` and collect current run |
| XML shows `skipped` without failing build | `@Disabled`, assumption, or test condition | Inspect `<skipped>` node and test code |
| Maven failed yet XML does not show it | Fork crash/timeout or pre-reporter error | Check console, dumps, JVM logs |
| CI lacks test trend | Wrong artifact glob or JUnit XML not published | Check CI config and workspace files |
| Root lacks reports | Parent POM has no unit tests | Look inside child modules |
| HTML missing | Surefire Report Plugin never ran | Distinguish HTML reports from XML |
| `Failed to execute goal surefire:test` | Test failure or plugin/fork fault | Read root exception, XML/TXT/dumps |
| XML report parser fails | Truncated file, bad encoding, differing format | Inspect with an XML parser rather than grep alone |

Short investigation sequence:

1. Check Maven command, exit code, and module name.
2. Confirm `maven-surefire-plugin:<version>:test` actually executed.
3. Check `skipTests`, `maven.test.skip`, `-Dtest=...`, profiles, and naming.
4. Confirm `reportsDirectory` from the effective POM.
5. List actual files, open XML/TXT, and inspect test cases.
6. If XML is incomplete, look for fork errors, dumps, JVM logs, and earlier-phase failures.
7. Re-run `mvn -B clean test` in an environment with proper permissions/debugging.
8. After fixing, confirm both **exit code** and **fresh reports**, rather than merely deleting stale files.

## 16. Test result review checklist

- [ ] Does the POM pin the Surefire Plugin version and follow matching parameter docs?
- [ ] Did the Maven command actually execute the `test` phase without skips?
- [ ] Is the report directory checked in the **right module**?
- [ ] Is fresh `TEST-*.xml` generated, valid XML, with total test count matching plan?
- [ ] Are `failures` and `errors` within policy limits?
- [ ] Are `skipped` tests reviewed explicitly rather than treated as passing?
- [ ] For failures/errors, have you read the test case name, message, and stack trace?
- [ ] Are TXT files used as quick summaries rather than replacing XML machine parsing?
- [ ] When stdout matters, did you verify `redirectTestOutputToFile` and `*-output.txt`?
- [ ] On fork issues, were dumps/dumpstreams and console errors collected?
- [ ] Does CI archive reports even when Maven fails, without mixing old builds?
- [ ] If using Failsafe, are integration test reports collected separately?
- [ ] Are reports free of leaked secrets or internal-only details?
- [ ] Was the final result verified from a **clean build** and real exit code?

**Conclusion:** Surefire stores unit test results by default under **`target/surefire-reports`**. `TEST-*.xml` feeds CI parsers, `*.txt` provides quick human summaries, `*-output.txt` captures redirected test output, and `*.dump`/`*.dumpstream` aid specialized crash diagnostics. Understanding file types, per-module paths, and report timing prevents mistaking "missing report" for "tests passed" and keeps build quality reproducible.

### Official documentation

- [Apache Maven Surefire Plugin — Introduction](https://maven.apache.org/surefire/maven-surefire-plugin/)
- [Maven Surefire Plugin 3.2.5 — surefire:test parameters](https://maven.apache.org/surefire-archives/surefire-3.2.5/maven-surefire-plugin/test-mojo.html)
- [Maven Surefire Plugin — Using Console Logs](https://maven.apache.org/surefire/maven-surefire-plugin/examples/logging.html)
- [Maven Surefire Plugin — Using System Properties](https://maven.apache.org/surefire/maven-surefire-plugin/examples/system-properties.html)
- [Maven Surefire Plugin — Using JUnit Platform](https://maven.apache.org/surefire/maven-surefire-plugin/examples/junit-platform.html)
- [Maven Surefire Report Plugin — Report and Report-only](https://maven.apache.org/surefire/maven-surefire-report-plugin/)
- [Maven Failsafe Plugin — integration-test reportsDirectory](https://maven.apache.org/surefire/maven-failsafe-plugin/integration-test-mojo.html)
- [Apache Maven — Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
