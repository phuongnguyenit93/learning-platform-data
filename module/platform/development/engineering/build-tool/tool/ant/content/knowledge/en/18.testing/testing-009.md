# Capturing stdout, stderr, and Generating XML Test Reports

When running Java tests with Apache Ant, useful information goes beyond pass or fail status. Tests may write diagnostic logs via `System.out`, warnings or errors via `System.err`, and need to generate structured reports for CI to archive or display results.

Ant's `<junit>` task supports capturing test output and routing that data to logs or formatters. When combined with the XML formatter, each test suite can produce a report file containing test counts, execution time, failures, errors, and the captured output.

## 1. Distinguishing stdout and stderr

In Java, the two standard output streams are commonly used as follows:

```java
System.out.println("Test started");
System.err.println("Could not load test fixture");
```

- `System.out` is standard output (stdout), typically used for result or progress information.
- `System.err` is standard error (stderr), typically used for warnings and error information.

These two streams are independent. When running an application from a terminal, the shell can redirect them separately. When running tests via Ant, the `<junit>` task can capture output from the test process and decide whether to display it in Ant's log, send it to formatters, or both.

Example JUnit 4 test:

```java
package com.example;

import org.junit.Test;

import static org.junit.Assert.assertEquals;

public class AppTest {

    @Test
    public void printsDiagnostics() {
        System.out.println("Starting calculation test");
        System.err.println("Diagnostic: using default test input");

        assertEquals(5, 2 + 3);
    }
}
```

When running the test, the two lines are written to two different streams. Without configuring appropriate output capture, a reader might only see the test summary without seeing this diagnostic information in the XML report.

## 2. Prerequisites for using the junit task

The `<junit>` task is an Ant optional task. The build environment needs the `ant-junit` task library and the JUnit library used by tests. For the examples below, assume the project uses JUnit 4 and has the required JARs in the `lib` directory.

Example structure:

```text
sample-app/
├── build.xml
├── lib/
│   ├── junit-4.13.2.jar
│   └── hamcrest-core-1.3.jar
├── src/
│   ├── main/java/com/example/App.java
│   └── test/java/com/example/AppTest.java
├── build/
│   ├── classes/
│   ├── test-classes/
│   └── reports/
└── dist/
```

JUnit/Hamcrest JARs are dependencies of the test project. `ant-junit` is the library providing the `<junit>` task to Ant and must be on Ant's classpath, typically placed in `ANT_HOME/lib` alongside other Ant libraries. These two sets of JARs serve different roles.

This example uses JUnit 4. Ant's classic `<junit>` task does not automatically act as a compatible runner for all JUnit 5 tests. If a project uses JUnit 5, use the JUnit Platform Console Launcher or an appropriate runner/integration and invoke the runner via Ant.

## 3. Configuring the test classpath

JUnit needs to find application classes, test classes, and test libraries. A reusable `path` can be created:

```xml
<path id="test.classpath">
    <pathelement location="build/classes"/>
    <pathelement location="build/test-classes"/>
    <fileset dir="lib">
        <include name="junit-*.jar"/>
        <include name="hamcrest-*.jar"/>
    </fileset>
</path>
```

`path` describes the classpath, and the `<junit>` task uses it with `<classpath refid="test.classpath"/>`. If tests use additional libraries, add the corresponding JARs to the classpath. Do not include test dependencies in runtime artifacts if the application does not need them when running.

## 4. Capturing stdout and stderr with the junit task

Two important attributes of the `<junit>` task are `showoutput` and `outputtoformatters`:

| Attribute | Effect |
|---|---|
| `showoutput="true"` | Displays test output in Ant's log |
| `outputtoformatters="true"` | Sends test output to configured formatters, such as the XML formatter |

By default, test output is not necessarily displayed or written to formatters. If you want both to see stdout/stderr in the build log and to include output in XML reports, enable both attributes.

```xml
<junit fork="true"
       printsummary="yes"
       showoutput="true"
       outputtoformatters="true">
    <classpath refid="test.classpath"/>
    <formatter type="xml" usefile="true"/>
    <test name="com.example.AppTest" todir="build/reports"/>
</junit>
```

In this example:

- `fork="true"` runs tests in a separate JVM.
- `showoutput="true"` sends test output to Ant's log.
- `outputtoformatters="true"` forwards output to formatters.
- `formatter type="xml"` selects the XML formatter.
- `usefile="true"` writes formatter output to files.
- `todir` specifies the report directory for the test being run.

If you only want to save output in XML for CI to parse without making the terminal log too long, set `showoutput="false"` and keep `outputtoformatters="true"`. If you want output to appear in both places, enable both.

## 5. Generating an XML report for a single test class

For a specific test class, use the nested `<test>` element:

```xml
<target name="test-one">
    <mkdir dir="build/reports"/>

    <junit fork="true"
           printsummary="yes"
           showoutput="true"
           outputtoformatters="true">
        <classpath refid="test.classpath"/>
        <formatter type="xml" usefile="true"/>
        <test name="com.example.AppTest"
              todir="build/reports"/>
    </junit>
</target>
```

Ant runs `com.example.AppTest` and the XML formatter generates the report in `build/reports`. With the standard XML formatter, the report filename typically follows the form `TEST-com.example.AppTest.xml`.

XML reports typically contain suite information such as:

- Test suite name and test class name.
- Counts of tests, failures, and errors.
- Total execution time.
- Stack traces and messages of assertion failures or test errors.
- Output elements such as `system-out` and `system-err` if output is forwarded to formatters.

Detailed names and structure can depend on the formatter and Ant version. CI systems typically recognize JUnit XML format by filename conventions and compatible report structure.

## 6. Generating XML reports for multiple test classes with batchtest

In real projects, avoid declaring each test class manually if they can be selected with a fileset. The nested `<batchtest>` element allows running multiple test classes found in the compiled classes directory:

```xml
<target name="test">
    <mkdir dir="build/reports"/>

    <junit fork="true"
           printsummary="yes"
           showoutput="true"
           outputtoformatters="true">
        <classpath refid="test.classpath"/>
        <formatter type="xml" usefile="true"/>

        <batchtest todir="build/reports">
            <fileset dir="build/test-classes">
                <include name="**/*Test.class"/>
                <exclude name="**/Abstract*.class"/>
            </fileset>
        </batchtest>
    </junit>
</target>
```

`batchtest` scans classes matching the fileset and runs them as test suites. The XML formatter creates a report for each executed test class. Include/exclude patterns can be adjusted according to the project's test naming conventions.

Do not select utility classes or abstract test bases if they are not runnable test suites. An overly broad fileset can cause JUnit to attempt to run unsuitable classes and produce test initialization errors.

## 7. Understanding formatters

The `<junit>` task supports multiple formatters. Common types:

| Formatter | Purpose | Usage |
|---|---|---|
| `plain` | Human-readable plain text report | Useful for logs or text files |
| `brief` | Short summary focused on results | Useful when wanting to reduce log volume |
| `xml` | Structured report in JUnit XML format | Suitable for CI and test analysis tools |

For example, both XML formatter and plain formatter can be configured:

```xml
<junit fork="true"
       printsummary="yes"
       showoutput="true"
       outputtoformatters="true">
    <classpath refid="test.classpath"/>
    <formatter type="plain" usefile="false"/>
    <formatter type="xml" usefile="true"/>
    <batchtest todir="build/reports">
        <fileset dir="build/test-classes">
            <include name="**/*Test.class"/>
        </fileset>
    </batchtest>
</junit>
```

The `plain` formatter with `usefile="false"` sends plain text presentation to the log instead of creating a separate file. The XML formatter still writes reports to files. When multiple formatters are configured, `outputtoformatters="true"` sends test output to the configured formatters; consider the amount of data written to avoid overly large reports.

## 8. Controlling output so logs do not get too long

Not every project wants to print all stdout and stderr of every test into the terminal. With a large test suite, logs can become very long and obscure error details.

A configuration often suitable for CI is keeping output in XML without printing everything to Ant's log:

```xml
<junit fork="true"
       printsummary="yes"
       showoutput="false"
       outputtoformatters="true">
    <classpath refid="test.classpath"/>
    <formatter type="xml" usefile="true"/>
    <batchtest todir="build/reports">
        <fileset dir="build/test-classes">
            <include name="**/*Test.class"/>
        </fileset>
    </batchtest>
</junit>
```

Summary results are still printed according to `printsummary`, while test output is routed to the XML formatter. Operators can open the failing suite's report to read `system-out` and `system-err`.

If you need to view output directly when debugging a test, temporarily enable `showoutput="true"` or run that test class individually. Do not leave verbose logging enabled by default for the entire suite if output volume is large.

## 9. Distinguishing test failures and test errors

In JUnit, a failure is typically an unmet assertion; an error is typically an exception or execution error not treated as an assertion failure. The `<junit>` task can record the two statuses separately.

Useful attributes:

- `failureproperty`: sets a property when a test failure occurs.
- `errorproperty`: sets a property when a test error occurs.
- `haltonfailure`: stops the build when a failure occurs.
- `haltonerror`: stops the build when an error occurs.

To still produce reports and then halt with a custom message, avoid halting immediately at the JUnit task and record the two properties first:

```xml
<target name="test">
    <junit fork="true"
           printsummary="yes"
           showoutput="false"
           outputtoformatters="true"
           haltonfailure="false"
           haltonerror="false"
           failureproperty="tests.failed"
           errorproperty="tests.error">
        <classpath refid="test.classpath"/>
        <formatter type="xml" usefile="true"/>
        <batchtest todir="build/reports">
            <fileset dir="build/test-classes">
                <include name="**/*Test.class"/>
            </fileset>
        </batchtest>
    </junit>

    <fail if="tests.error"
          message="Test execution encountered an error. Inspect the XML reports in build/reports."/>
    <fail if="tests.failed"
          message="One or more tests failed. Inspect the XML reports in build/reports."/>
</target>
```

In this configuration, the JUnit task can finish writing reports after running tests. Ant then checks the properties and halts the build with the appropriate message. The failure/error property is set when the corresponding issue type occurs; `if` checks for the existence of that property.

If custom messages or additional processing are not needed, set `haltonfailure="true"` and `haltonerror="true"` to instruct the task to halt the build immediately upon encountering the corresponding error. Choose a clear strategy, avoiding halting early while expecting a subsequent aggregation step to always execute.

## 10. Example test generating both stdout and stderr

A simple test can write output and then check results:

```java
package com.example;

import org.junit.Test;

import static org.junit.Assert.assertEquals;

public class CalculatorTest {

    @Test
    public void addsNumbers() {
        System.out.println("Running addsNumbers");
        System.err.println("Input values: 2 and 3");

        int result = 2 + 3;

        assertEquals(5, result);
    }

    @Test
    public void reportsFailure() {
        System.out.println("Running reportsFailure");
        System.err.println("Expected value is 10");

        assertEquals("The result must be 10", 10, 2 + 3);
    }
}
```

The first test passes; the second produces an assertion failure. With `showoutput="true"`, the output lines can be seen in Ant's log. With `outputtoformatters="true"` and the XML formatter, output is forwarded to the report so readers can view it alongside suite results.

In this illustrative example, the second test intentionally fails. Do not keep failing assertions in a release test suite; use it to observe how the report records failures, then fix or remove the experimental test.

## 11. Reading JUnit XML structure

The XML formatter generates structured data. An abridged report might look like:

```xml
<testsuite name="com.example.CalculatorTest"
           tests="2"
           failures="1"
           errors="0"
           time="0.012">
    <testcase classname="com.example.CalculatorTest"
              name="addsNumbers"
              time="0.004"/>
    <testcase classname="com.example.CalculatorTest"
              name="reportsFailure"
              time="0.008">
        <failure message="The result must be 10" type="java.lang.AssertionError">
            ... stack trace ...
        </failure>
    </testcase>
    <system-out><![CDATA[Running addsNumbers
Running reportsFailure]]></system-out>
    <system-err><![CDATA[Input values: 2 and 3
Expected value is 10]]></system-err>
</testsuite>
```

This is a simplified illustration of common structure, not fixed content for every formatter version. In real reports, there may be additional properties, timestamps, test case details, stack traces, and other metadata.

Fields commonly used by CI systems:

- `tests`: total number of test cases.
- `failures`: number of assertion failures.
- `errors`: number of test errors.
- `time`: execution time.
- `<failure>` or `<error>`: details of unsuccessful tests.
- `<system-out>` and `<system-err>`: standard output and error output recorded by the formatter.

If XML lacks `system-out` or `system-err`, check `outputtoformatters`, whether tests actually write to those streams, and how the formatter is configured.

## 12. Organizing the report directory and cleaning old outputs

Store reports in a stable directory such as `build/reports/junit`. Before each run, delete old reports so CI does not accidentally read stale results from a previous run.

```xml
<property name="reports.dir" location="${basedir}/build/reports/junit"/>

<target name="prepare-reports">
    <delete dir="${reports.dir}"/>
    <mkdir dir="${reports.dir}"/>
</target>

<target name="test" depends="prepare-reports">
    <junit fork="true"
           printsummary="yes"
           showoutput="false"
           outputtoformatters="true"
           haltonfailure="false"
           haltonerror="false"
           failureproperty="tests.failed"
           errorproperty="tests.error">
        <classpath refid="test.classpath"/>
        <formatter type="xml" usefile="true"/>
        <batchtest todir="${reports.dir}">
            <fileset dir="build/test-classes">
                <include name="**/*Test.class"/>
            </fileset>
        </batchtest>
    </junit>

    <fail if="tests.error"
          message="JUnit reported test errors. See ${reports.dir}."/>
    <fail if="tests.failed"
          message="JUnit reported test failures. See ${reports.dir}."/>
</target>
```

In this example, old reports are deleted before tests run. This is suitable when the report directory only holds outputs generated from a single run. If CI needs to preserve history, have CI archive reports after each job or create a separate directory per build identifier rather than keeping old files in the same directory.

Do not delete source directories or directories containing release artifacts in the report-preparation target. Clean only the output directory dedicated to tests.

## 13. Integrating XML reports with CI

Most CI systems can parse JUnit XML format or have plugins to collect reports. Ant only needs to generate reports into a stable directory; the pipeline configures a publish test results step pointing to the corresponding file pattern.

Example job artifact structure:

```text
build/reports/junit/
├── TEST-com.example.AppTest.xml
├── TEST-com.example.CalculatorTest.xml
└── TEST-com.example.RepositoryTest.xml
```

Actual filenames depend on test class names and the formatter. In CI, use a glob matching Ant's convention, such as `build/reports/junit/TEST-*.xml`.

Archive reports even when tests fail. Configuring the JUnit task with `haltonfailure="false"`/`haltonerror="false"`, recording properties, and calling `<fail>` afterward is one way to ensure reports are generated before the build finishes as failed. The CI pipeline should also be configured to collect reports when the job fails, not only when it succeeds.

## 14. Common errors and troubleshooting

| Symptom | Common cause | Resolution |
|---|---|---|
| `<junit>` task not recognized | Missing optional task library `ant-junit` or task not loaded | Check Ant installation and Ant's classpath |
| `org.junit.Test` not found | JUnit JAR not on test classpath | Add JUnit to `test.classpath` |
| Tests run but XML has no stdout/stderr | `outputtoformatters` not enabled or tests do not write output | Enable `outputtoformatters="true"` and check `System.out`/`System.err` |
| Terminal does not show test output | `showoutput` is false | Enable `showoutput="true"` when debugging directly |
| Logs too long | Displaying output of all tests | Disable `showoutput`, keep output in XML formatter |
| No report for a test class | Fileset did not select the class or class is not a valid test | Check `build/test-classes` and include pattern |
| CI shows 0 tests | CI points to wrong directory or wrong XML glob | Check `todir`, report filenames, and publish pattern |
| CI reads old reports | Reports not cleaned before new run | Delete output directory or use a separate directory per job |
| Build halts before report aggregation step | `haltonfailure` or `haltonerror` enabled too early | Set properties, let the task complete reports, then fail in a later step |

## 15. Practice exercises

1. Create two JUnit 4 tests: one passing test and one intentionally failing test.
2. Have each test write one line via `System.out` and one line via `System.err`.
3. Run `<junit>` with `showoutput="true"` to observe output in Ant's log.
4. Enable `outputtoformatters="true"` and the XML formatter, then open the report to find `system-out` and `system-err`.
5. Set `showoutput="false"` while keeping `outputtoformatters="true"`; verify output is still saved in the report without printing everything to Ant's log.
6. Switch from `<test>` to `<batchtest>` to run multiple test classes.
7. Use `failureproperty` and `errorproperty`, set `haltonfailure`/`haltonerror` to false, and halt with `<fail>` after reports are generated.
8. Clean old reports before running and configure CI to collect `TEST-*.xml`.
9. Fix the intentionally failing test, rerun, and verify the failure count in XML drops to 0.

After the exercise, learners should be able to explain the difference between `showoutput` and `outputtoformatters`, how the XML formatter stores results, the role of `batchtest`, and how to ensure reports are still generated before a build terminates in failure.

## 16. Principles for project adoption

Keep stdout/stderr purposeful: only log information useful for diagnostics, and do not print secrets or sensitive data. Use `showoutput` to decide whether to include output in Ant's log; use `outputtoformatters` to send output to the XML formatter. Generate reports into a dedicated directory, delete or isolate old reports, and configure CI to collect XML even when tests fail.

For large test suites, prefer storing per-suite details in XML and keeping terminal logs at summary level. When a test fails, developers can open the corresponding report to inspect assertions, stack traces, stdout, and stderr without searching through thousands of log lines.
