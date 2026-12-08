# Aggregating HTML Reports with `junitreport` and Compatible XML Formats

When running automated tests with Apache Ant, individual test results can be written as XML files. These files are suitable for CI tools to parse by machine, but hard to scan quickly when needing to see which tests passed, which failed, and where errors occurred. The `<junitreport>` task aggregates JUnit XML result files into an HTML report for the development team to view in a browser.

To generate the report, understand the two distinct steps:

1. The `<junit>` task runs tests and writes results using the XML formatter.
2. The `<junitreport>` task reads those XML files, aggregates test suites, and generates HTML.

`junitreport` does not run tests itself. Without properly formatted input XML files, the task cannot produce a meaningful report.

## 1. Report generation flow

A testing build typically has the following flow:

```text
Compiled test code
          |
          v
      <junit>
          |
          | formatter type="xml"
          v
  XML per test suite
          |
          v
    <junitreport>
          |
          +----> Aggregated XML
          |
          v
    XSLT transformation
          |
          v
       HTML report
```

The XML directory and HTML directory should be kept separate. XML is input data for tools to process; HTML is a deliverable for human readers. When needing to rerun tests, you can delete the old XML directory to prevent results from a previous run from entering the new report.

## 2. Generating XML results from the `<junit>` task

The `<junit>` task supports formatters. To write XML results, declare `<formatter type="xml"/>`. With `batchtest`, the `todir` attribute specifies the directory storing result files.

```xml
<project name="junit-report-example" default="test">
    <property name="test.src.dir" location="src/test"/>
    <property name="test.classes.dir" location="build/test-classes"/>
    <property name="main.classes.dir" location="build/classes"/>
    <property name="test.xml.dir" location="build/test-results"/>

    <target name="test">
        <!-- Remove old results so the report only includes the current run. -->
        <delete dir="${test.xml.dir}"/>
        <mkdir dir="${test.xml.dir}"/>

        <junit fork="true"
               printsummary="yes"
               haltonfailure="no">
            <classpath>
                <pathelement location="${main.classes.dir}"/>
                <pathelement location="${test.classes.dir}"/>
                <pathelement location="lib/junit.jar"/>
            </classpath>

            <formatter type="xml"/>

            <batchtest todir="${test.xml.dir}">
                <fileset dir="${test.src.dir}">
                    <include name="**/*Test.java"/>
                </fileset>
            </batchtest>
        </junit>
    </target>
</project>
```

Key points to note:

- `formatter type="xml"` tells the JUnit formatter to write results in XML format.
- `batchtest` runs a group of tests selected by a fileset. The example above finds source files ending in `Test.java`; the corresponding compiled classes must be present on the classpath.
- `todir` on `batchtest` is the directory holding XML results. With the default XML formatter, filenames typically take the form `TEST-<test-class-name>.xml`.
- `fork="true"` runs tests in a separate JVM, isolating test state from Ant's JVM.
- `haltonfailure="no"` allows the target to continue after test failures so reports are still generated. A result-checking step is needed after report completion if the build must return a failure status.

The JUnit task is an Ant optional task. The execution environment needs Ant JUnit support and a compatible JUnit library on the appropriate classpath. If Ant reports that it does not recognize the `junit` task, check the optional task installation and classpath before inspecting test configuration.

## 3. Aggregating XML and generating HTML with `<junitreport>`

After `<junit>` produces XML files, use `<junitreport>` to read them. A fileset inside `junitreport` specifies input files; the `<report>` element specifies the format and HTML directory.

```xml
<project name="junit-report-example"
         default="test-report">

    <property name="test.xml.dir" location="build/test-results"/>
    <property name="test.html.dir" location="build/reports/junit"/>

    <target name="test-report">
        <junitreport todir="${test.xml.dir}">
            <fileset dir="${test.xml.dir}">
                <include name="TEST-*.xml"/>
            </fileset>

            <report format="frames"
                    todir="${test.html.dir}"/>
        </junitreport>
    </target>
</project>
```

`junitreport` performs two related tasks:

1. Reads the selected XML files and generates aggregated data in the task's `todir` directory.
2. Uses XSLT stylesheets to transform the result data into HTML in the `<report>` element's `todir`.

The two `todir` attributes serve different roles. `junitreport todir` is where the task stores aggregated XML data; `report todir` is where HTML pages and report assets are stored. Do not confuse them as having the same meaning.

### Choosing the HTML layout

The `format` attribute of `<report>` supports two presentation layouts:

| Value | Output | When to use |
|---|---|---|
| `frames` | Report split into navigation and content frames | When wanting to browse suites, packages, and tests in separate panes |
| `noframes` | HTML report without frames | When needing a simpler page or viewing environments unfriendly to frames |

Example generating a report without frames:

```xml
<junitreport todir="build/test-results">
    <fileset dir="build/test-results">
        <include name="TEST-*.xml"/>
    </fileset>
    <report format="noframes" todir="build/reports/junit"/>
</junitreport>
```

If you want to customize the appearance, provide a stylesheet directory using the `styledir` attribute of `<report>`:

```xml
<report format="frames"
        todir="build/reports/junit"
        styledir="config/junit-xsl"/>
```

The stylesheet directory must contain the XSL files required by the selected report format. When customizing stylesheets, start from the default stylesheets matching the Ant version in use and preserve the XML structure that the stylesheets expect to read.

## 4. XML format compatible with JUnitReport

`junitreport` needs test result XML data structured in a way Ant's processor and stylesheets understand. The safest option is letting the `<junit>` task generate files via `formatter type="xml"`; the output format is then designed specifically as input for `junitreport`.

A JUnit-structured result file typically has a `<testsuite>` root element, `<testcase>` child elements, and failure details inside `<failure>` or `<error>`. The abridged example below illustrates the key components:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<testsuite name="com.example.CalculatorTest"
           tests="3"
           failures="1"
           errors="0"
           time="0.025">
    <properties>
        <property name="java.version" value="21"/>
    </properties>

    <testcase classname="com.example.CalculatorTest"
              name="addsTwoNumbers"
              time="0.003"/>

    <testcase classname="com.example.CalculatorTest"
              name="subtractsTwoNumbers"
              time="0.002"/>

    <testcase classname="com.example.CalculatorTest"
              name="rejectsInvalidInput"
              time="0.020">
        <failure message="Expected 4 but was 5"
                 type="java.lang.AssertionError">
            java.lang.AssertionError: Expected 4 but was 5
            at com.example.CalculatorTest.rejectsInvalidInput(CalculatorTest.java:42)
        </failure>
    </testcase>

    <system-out><![CDATA[Running CalculatorTest]]></system-out>
    <system-err><![CDATA[]]></system-err>
</testsuite>
```

This is a structural illustration, not a guarantee that every test framework version emits identical XML. Different producers may add or omit attributes, use a different root element, or represent skipped states in their own way. Ant's `junitreport` is designed around XML produced by Ant's JUnit formatter; a file labeled "JUnit XML" from another framework may not be fully compatible.

### Meaning of key elements

| Element | Role |
|---|---|
| `testsuite` | Groups results of a test class or suite; holds total tests, failures, errors, and time stats |
| `testcase` | One test method, typically with `classname`, `name`, and `time` |
| `failure` | Test ran, but an assertion or expected condition did not hold |
| `error` | Test encountered an execution error outside normal assertion outcomes, such as an unhandled exception |
| `properties` / `property` | Environment or configuration metadata associated with the suite |
| `system-out` | stdout content captured from the test if supported by the formatter |
| `system-err` | stderr content captured from the test if supported by the formatter |

`tests`, `failures`, `errors`, and time figures must be consistent with recorded testcases. XML content must be well-formed: opening/closing tags properly paired, special characters escaped, and attribute values quoted. When containing `<` or `&` in regular content, use `&lt;` or `&amp;`; for multi-line text content, CDATA can be used where appropriate.

### Why can valid XML still fail to produce a proper report?

Well-formed XML only proves the document has valid XML syntax. It does not prove the test result structure matches what `junitreport` stylesheets expect. A custom XML file may parse successfully yet lack `testsuite`, `testcase`, and `failure` in the positions or names Ant expects. When integrating another framework, compare its actual output against output generated by Ant's JUnit formatter, then test reporting with a small suite before putting it into the main pipeline.

## 5. Combining steps into a complete target

The example below runs tests, generates HTML, and still marks the build failed if tests have errors. `failureproperty` and `errorproperty` allow capturing failure outcomes while `haltonfailure="no"` keeps the task from stopping before the report aggregation step.

```xml
<project name="complete-junit-report" default="verify">
    <property name="test.src.dir" location="src/test"/>
    <property name="test.xml.dir" location="build/test-results"/>
    <property name="test.html.dir" location="build/reports/junit"/>

    <target name="verify">
        <delete dir="${test.xml.dir}"/>
        <delete dir="${test.html.dir}"/>
        <mkdir dir="${test.xml.dir}"/>

        <junit fork="true"
               printsummary="yes"
               haltonfailure="no"
               failureproperty="tests.failed"
               errorproperty="tests.errored">
            <classpath>
                <pathelement location="build/classes"/>
                <pathelement location="build/test-classes"/>
                <pathelement location="lib/junit.jar"/>
            </classpath>

            <formatter type="xml"/>

            <batchtest todir="${test.xml.dir}">
                <fileset dir="${test.src.dir}">
                    <include name="**/*Test.java"/>
                </fileset>
            </batchtest>
        </junit>

        <junitreport todir="${test.xml.dir}">
            <fileset dir="${test.xml.dir}">
                <include name="TEST-*.xml"/>
            </fileset>
            <report format="frames" todir="${test.html.dir}"/>
        </junitreport>

        <!-- Keep reports available for inspection before returning a failed build status. -->
        <fail if="tests.failed" message="JUnit tests failed; see ${test.html.dir}"/>
        <fail if="tests.errored" message="JUnit tests had errors; see ${test.html.dir}"/>
    </target>
</project>
```

Order is critical: run tests first, aggregate XML second, and finally mark the build as failed. If `fail` is placed right after `<junit>`, the target will stop before `<junitreport>` executes. In a larger pipeline, `test`, `test-report`, and `verify` can be split into separate targets, provided the report-generating target always runs after XML files exist.

If `<junit>` produces no XML—for instance, the fileset finds no tests—`junitreport`'s fileset will also have no input. Check the number of selected tests and actual files in `test.xml.dir` before concluding the bug is in XSLT.

## 6. Organizing directories and managing stale results

A common structure:

```text
build/
├── test-results/
│   ├── TEST-com.example.CalculatorTest.xml
│   └── TEST-com.example.UserServiceTest.xml
└── reports/
    └── junit/
        ├── index.html
        └── ... stylesheet assets ...
```

Keeping XML and HTML in two separate directories makes it easy to distinguish input data from the final deliverable. XML can be archived as a CI artifact for another tool to re-read, while HTML is for developers to download or view directly.

Before each new run, delete the input XML directory or use a separate directory per build number. Simply overwriting identically named files leaves behind stale XML files from deleted or renamed tests, which can still be picked up by the fileset and appear in the report. Deleting the HTML directory before reporting also avoids keeping pages or assets no longer generated in the current run.

The fileset pattern must match the exact result files. For instance, `TEST-*.xml` matches names typically generated by Ant's XML formatter. If using a broad pattern like `**/*.xml`, ensure the directory does not contain configuration XMLs, old aggregated XMLs, or non-test-result documents.

## 7. Common errors and troubleshooting

1. **`junitreport` cannot find input files.** Check `<formatter type="xml"/>`, `todir` on batchtest, and the pattern in the fileset. Open the results directory to confirm `TEST-*.xml` files exist.
2. **`<junit>` or `<junitreport>` task is not recognized.** Check Ant JUnit support and Ant's classpath. Ensure required JARs are installed where Ant loads optional tasks.
3. **Report has no tests or zero statistics.** The test fileset may not select the right sources/classes, input XML is empty, or XML lacks the suite/testcase structure required by the report. Inspect input XML files before inspecting HTML.
4. **XML parse error.** Check unescaped special characters, missing closing tags, encoding, and log content written directly into XML. If generating XML manually, use an XML writer instead of arbitrary string concatenation.
5. **Old tests appear in the report.** Delete the XML directory before running tests or create a unique output directory for each build. Narrow the fileset to include only current result XMLs.
6. **Tests fail so HTML is not generated.** Check `haltonfailure`. If reports must always be generated, let the JUnit task continue after test failures, record status with properties, and use `<fail>` after the `junitreport` step.
7. **HTML report does not have the expected layout.** Check `format` (`frames` or `noframes`), the `todir` directory, and stylesheets. If using `styledir`, ensure the directory contains the XSL files required for the report layout.
8. **XML from another framework does not display completely.** "JUnit XML" is a generic term covering many output variants. Compare its actual structure with files produced by Ant's XML formatter, especially the root element, `testsuite`, `testcase`, `failure`, and `error`.
9. **Build reports success despite test errors.** If `haltonfailure="no"` was set only to generate reports, add a post-report check such as `failureproperty`/`errorproperty` and `<fail>`. Generating HTML successfully does not mean tests passed.

## 8. CI usage workflow

To get verifiable and consistent results across builds:

1. Compile tests and prepare the classpath containing application code, test classes, and JUnit.
2. Delete or create a fresh result XML directory for the current run.
3. Run `<junit>` with the XML formatter and select tests via an explicit fileset.
4. Confirm input XML files were generated; use a pattern matching only result files.
5. Run `<junitreport>` to generate HTML and aggregated XML.
6. Archive the HTML directory as an artifact for human readers; archive XML if CI or other tools need machine processing.
7. After reports are generated, mark the build failed if any test failures or errors occurred.

## References

- [Apache Ant Manual — JUnit Task](https://ant.apache.org/manual/Tasks/junit.html): running tests, batchtest, XML formatter, and result-control attributes.
- [Apache Ant Manual — JUnitReport Task](https://ant.apache.org/manual/Tasks/junitreport.html): aggregating XML result files and generating HTML reports using XSLT.
- [Apache Ant Manual — FileSet](https://ant.apache.org/manual/Types/fileset.html): selecting input XML files using include/exclude patterns.
