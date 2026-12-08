# Measuring Test Coverage with JaCoCo Ant Tasks

Test coverage indicates which parts of the source code were executed when running a test suite. In Apache Ant, you can integrate **JaCoCo Ant Tasks** to collect execution data, generate HTML/XML/CSV reports, and enforce coverage thresholds in the build process.

JaCoCo does not replace a testing framework such as JUnit. JUnit runs test cases and checks outcomes; JaCoCo observes bytecode executed inside the JVM, records coverage data, and aggregates that data into reports. Ant connects these steps into a repeatable workflow:

~~~text
Compile source code and tests
          |
          v
Run tests in a JVM with JaCoCo agent
          |
          v
Record execution data (.exec)
          |
          v
Generate HTML / XML / CSV reports
          |
          v
Check coverage thresholds
          |
          v
Build succeeds or fails according to rules
~~~

## 1. What Is Test Coverage?

When tests run, certain classes, methods, statements, and conditional branches are executed. Coverage measures the portion of code executed relative to the total code analyzed by the tool.

Example class with a method:

~~~java
public class Discount {
    public double calculate(double price, boolean member) {
        if (member) {
            return price * 0.9;
        }
        return price;
    }
}
~~~

If the test suite only calls the method with member = true, the member branch is executed, while the remaining branch is not. The report can highlight uncovered lines or branches.

Coverage helps answer questions such as:

- How many lines of code did the tests execute?
- Have conditional branches been adequately tested?
- Which methods or classes have not been touched by tests?
- After a change, did coverage drop below the project's threshold?

Coverage does not prove a program is correct. A line can be executed without its output being asserted. Therefore, read coverage alongside assertion quality, test design, and edge cases.

## 2. JaCoCo and Core Components

JaCoCo (Java Code Coverage) is a coverage measurement tool for Java applications. JaCoCo operates on compiled bytecode and can collect data from a JVM running tests or an application.

In an Ant workflow, commonly used components include:

| Component | Role |
|---|---|
| JaCoCo Ant JAR | Provides JaCoCo tasks to the build file. |
| jacoco:coverage | Wraps a task that forks a JVM with the JaCoCo Java agent to collect data. |
| Execution data (.exec) | Stores class info and which probes were executed. |
| jacoco:report | Reads execution data and class files to generate reports. |
| jacoco:check | Compares coverage against declared thresholds. |
| jacoco:merge | Merges multiple execution data files into a single file. |
| jacoco:dump | Fetches execution data from a JaCoCo agent running in TCP server mode. |

In most project builds, the three most important tasks are coverage, report, and check.

### 2.1. Installing JaCoCo Ant Tasks in the Build

Download a JaCoCo release compatible with your JDK and place the Ant integration file, typically named jacocoant.jar, into the project's tools directory, for example:

~~~text
project/
├── build.xml
├── tools/
│   └── jacocoant.jar
├── src/
├── test/
└── build/
~~~

Declare the namespace and taskdef at the top of the build file:

~~~xml
<project name="coverage-demo"
         default="coverage"
         basedir="."
         xmlns:jacoco="antlib:org.jacoco.ant">

    <property name="jacoco.ant.jar" location="tools/jacocoant.jar"/>

    <taskdef uri="antlib:org.jacoco.ant"
             resource="org/jacoco/ant/antlib.xml">
        <classpath>
            <pathelement location="${jacoco.ant.jar}"/>
        </classpath>
    </taskdef>

</project>
~~~

Meaning:

- xmlns:jacoco declares the namespace for JaCoCo tasks.
- taskdef loads task definitions from the org/jacoco/ant/antlib.xml resource.
- classpath tells Ant where to locate the JAR containing the tasks.
- Tasks are invoked with the jacoco: prefix, such as jacoco:coverage and jacoco:report.

The JaCoCo Ant JAR must be present when Ant reads the build file. If the task reports a missing namespace or fails to load tasks, check the JAR path, library version, and namespace declaration.

### 2.2. Distinguishing the JaCoCo Ant JAR and JaCoCo Agent

The JaCoCo Ant JAR provides tasks to orchestrate the build workflow. The agent is the component attached to the JVM to observe bytecode while the program runs.

When using jacoco:coverage, the task manages attaching the agent to the child JVM spawned by the nested task. Therefore, you typically do not need to write -javaagent options manually with this integration approach.

Do not confuse the two roles:

- The JaCoCo Ant JAR lets Ant understand JaCoCo tasks.
- The JaCoCo agent collects execution data inside the JVM.
- The .exec file stores results for use by the report and check tasks.

## 3. Configuring Coverage Collection with jacoco:coverage

### 3.1. The coverage Task Wraps a JVM-Launching Task

jacoco:coverage usually wraps an Ant task capable of launching a separate JVM, such as java or junit. The JaCoCo agent is attached to that JVM and records execution data.

Example running a Java application:

~~~xml
<jacoco:coverage destfile="build/coverage/app.exec">
    <java classname="com.example.Main"
          fork="true"
          failonerror="true">
        <classpath>
            <pathelement location="build/classes"/>
        </classpath>
    </java>
</jacoco:coverage>
~~~

Key points:

- destfile specifies the file receiving execution data.
- The java task must run in a forked JVM (fork="true") so the agent can attach to that process.
- failonerror="true" causes Ant to fail if the program exits with a non-zero exit code.
- The program's classpath is declared just like running Java normally.

For JUnit tests, the same principle applies: place the JUnit task inside jacoco:coverage and enable forking for the test-execution JVM.

### 3.2. Collecting Coverage When Running JUnit

Example:

~~~xml
<jacoco:coverage destfile="build/coverage/tests.exec">
    <junit fork="true"
           forkmode="once"
           printsummary="yes"
           haltonfailure="true">
        <classpath refid="test.classpath"/>
        <formatter type="plain"/>
        <batchtest todir="build/test-reports">
            <fileset dir="build/test-classes">
                <include name="**/*Test.class"/>
            </fileset>
        </batchtest>
    </junit>
</jacoco:coverage>
~~~

Here:

- fork="true" runs tests in a separate JVM so the JaCoCo agent can attach.
- forkmode="once" uses one JVM for the test run under this configuration.
- classpath provides application classes, test classes, and JUnit libraries.
- batchtest discovers test classes by pattern.
- haltonfailure="true" fails the build if tests fail.

If JUnit runs across multiple JVMs, each JVM must be configured properly for data collection. Verify execution data after the run to make sure every test process writes to the expected location.

### 3.3. Choosing the Execution Data File Location

Typically, the .exec file is stored in the build directory:

~~~xml
<property name="coverage.dir" location="build/coverage"/>
<property name="coverage.exec" location="${coverage.dir}/tests.exec"/>
~~~

Create the directory before running tests:

~~~xml
<target name="prepare-coverage">
    <mkdir dir="${coverage.dir}"/>
</target>
~~~

You can configure append on the coverage task:

~~~xml
<jacoco:coverage destfile="${coverage.exec}" append="false">
    <!-- Wrapped test task goes here -->
</jacoco:coverage>
~~~

append="false" writes data for this run without appending to existing data in the file. This suits clean builds where each test run produces a fresh execution data set.

If you want to accumulate data across multiple runs, make sure you know which data belongs to the same bytecode version and choose append or merge intentionally. Do not accidentally reuse stale data from an earlier test run for the current build's report.

### 3.4. Selected Data Collection Options

The coverage task provides options controlling the JaCoCo agent, commonly including:

| Attribute | Meaning |
|---|---|
| destfile | File storing execution data. |
| append | Whether to append data to an existing file. |
| sessionid | Attaches a session ID to collected data. |
| dumponexit | Writes data when the JVM exits. |
| output | How the agent outputs data, such as file writing or TCP communication. |
| address, port | Address and port used in TCP mode. |
| includes, excludes | Filters classes to instrument. |
| classdumpdir | Directory storing dumps of classes processed by the agent. |

For ordinary builds, destfile and append are usually sufficient. Only configure TCP mode or class filtering when specifically needed.

includes and excludes on the agent control which classes are instrumented. Restricting which classes appear in the report can also be done via fileset in the classfiles section of report. These two filtering steps serve different purposes.

## 4. Generating Reports with jacoco:report

Execution data is only raw data. To view coverage by package, class, method, and source line, use the jacoco:report task.

### 4.1. Data Sources Needed for the Report

A JaCoCo report requires three groups of inputs:

1. **Execution data**: the .exec file obtained when running tests.
2. **Class files**: compiled bytecode of the application to analyze.
3. **Source files**: source code so the HTML report can display source lines.

Example:

~~~xml
<jacoco:report>
    <executiondata>
        <file file="build/coverage/tests.exec"/>
    </executiondata>

    <structure name="Coverage Demo">
        <classfiles>
            <fileset dir="build/classes"/>
        </classfiles>

        <sourcefiles encoding="UTF-8">
            <fileset dir="src/main/java"/>
        </sourcefiles>
    </structure>

    <html destdir="build/reports/jacoco/html"/>
    <xml destfile="build/reports/jacoco/jacoco.xml"/>
    <csv destfile="build/reports/jacoco/jacoco.csv"/>
</jacoco:report>
~~~

executiondata can accept one or more execution data files. classfiles points to the application code's bytecode. sourcefiles points to the corresponding source code. The html, xml, and csv elements choose which report formats to generate.

### 4.2. HTML Report

HTML is convenient for developers to open in a browser and inspect details:

- Overall coverage summary of the entire bundle.
- Coverage by package and class.
- Methods that were or were not executed.
- Source lines highlighted by coverage status.
- Conditional branches executed or missed.

destdir specifies the HTML report directory. After running the report target, open index.html inside this directory.

Example:

~~~xml
<html destdir="build/reports/jacoco/html"/>
~~~

### 4.3. XML and CSV Reports

XML is commonly consumed by CI tools or code quality analysis systems. CSV is convenient when importing data into spreadsheets or processing with scripts.

~~~xml
<xml destfile="build/reports/jacoco/jacoco.xml"/>
<csv destfile="build/reports/jacoco/jacoco.csv"/>
~~~

All three formats can be generated in a single report run. If only developer-facing reports are needed, HTML can be the primary output; if the pipeline needs to read coverage automatically, emit XML.

### 4.4. Class Files Must Match the Tested Bytecode

JaCoCo links execution data to classes using bytecode identity information. If you recompile source code after running tests and still use the old .exec file, the data may fail to match the new class files.

A safe workflow is:

~~~text
Compile
  |
  v
Run tests with JaCoCo
  |
  v
Generate report from the same compiled classes
~~~

Do not modify or overwrite the class output directory between the test and report steps. If a rebuild is needed, rerun tests to generate matching execution data.

## 5. Understanding Coverage Metrics

JaCoCo provides several counter types. Each counter describes a different perspective of the analyzed code.

| Counter | Meaning |
|---|---|
| INSTRUCTION | Number of bytecode instructions executed. |
| LINE | Number of executable source lines executed. |
| BRANCH | Conditional branches, such as true/false branches of if or switch branches. |
| COMPLEXITY | Cyclomatic complexity covered. |
| METHOD | Number of methods executed. |
| CLASS | Number of classes with at least one executed method. |

For each counter, JaCoCo can report:

- MISSEDCOUNT: number of uncovered elements.
- COVEREDCOUNT: number of covered elements.
- TOTALCOUNT: total number of elements.
- COVEREDRATIO: covered ratio.
- MISSEDRATIO: missed ratio.

For example, if 80 lines are covered out of 100 total lines, line coverage is 0.80, equivalent to 80%.

### 5.1. Instruction Coverage and Line Coverage

Instruction coverage is based on bytecode. A single Java line can compile into multiple bytecode instructions, so instruction coverage and line coverage are not necessarily equal.

Line coverage is easy for developers to read because it maps directly to source lines. Instruction coverage is useful when inspecting execution granularity at the bytecode level.

### 5.2. Branch Coverage

Branch coverage measures branches in conditions and branching constructs recognized by JaCoCo.

Example:

~~~java
if (amount > 100) {
    return amount * 0.9;
}
return amount;
~~~

To cover both branches, tests need at least one case where amount > 100 and one case where the condition is not met.

A line can be marked covered even if one branch on that line was never executed. Therefore, high line coverage does not guarantee high branch coverage.

### 5.3. Complexity Coverage

Cyclomatic complexity reflects the number of linearly independent paths through a method's control flow. JaCoCo estimates covered complexity based on branches and methods.

This metric can help identify methods with many branches that few tests exercise. It does not replace evaluating design or code maintainability.

### 5.4. Do Not Mechanically Aim for 100%

Some lines may be hard or unnecessary to test directly, such as generated code, trivial forwarding code, or integration code tied to external systems. Coverage goals should reflect the project's risks and value.

Review uncovered lines and branches to decide whether additional tests are needed. Do not add tests solely to raise percentages without verifying real behavior.

## 6. Setting Quality Thresholds with jacoco:check

The jacoco:check task turns coverage into a build condition. If coverage falls below defined thresholds, the task reports a violation and can fail the build.

Example requiring at least 80% line coverage and 70% branch coverage at the bundle level:

~~~xml
<jacoco:check>
    <executiondata>
        <file file="build/coverage/tests.exec"/>
    </executiondata>

    <rules>
        <rule element="BUNDLE">
            <limits>
                <limit counter="LINE"
                       value="COVEREDRATIO"
                       minimum="0.80"/>

                <limit counter="BRANCH"
                       value="COVEREDRATIO"
                       minimum="0.70"/>
            </limits>
        </rule>
    </rules>
</jacoco:check>
~~~

Meaning:

- element="BUNDLE" applies the rule to the entire analyzed application.
- counter="LINE" selects line coverage.
- counter="BRANCH" selects branch coverage.
- value="COVEREDRATIO" specifies checking the covered ratio.
- minimum="0.80" sets the minimum to 0.80, equivalent to 80%.

Note: JaCoCo uses a ratio from 0 to 1 in the minimum attribute, not a percentage from 0 to 100. Thus, 75% is written as 0.75.

### 6.1. Checking by Package or Class

Besides BUNDLE, rules can apply to other levels such as PACKAGE, CLASS, SOURCEFILE, or METHOD depending on needs and JaCoCo version.

Illustrative example of a per-package threshold:

~~~xml
<jacoco:check>
    <executiondata>
        <file file="build/coverage/tests.exec"/>
    </executiondata>

    <rules>
        <rule element="PACKAGE">
            <limits>
                <limit counter="LINE"
                       value="COVEREDRATIO"
                       minimum="0.75"/>
            </limits>
        </rule>
    </rules>
</jacoco:check>
~~~

When applying rules at finer granularities, consider packages or classes with very few lines of code. A small class can have large ratio swings from a single missing test. You may need total-count rules or scope rules suited to the project structure.

### 6.2. Choosing Appropriate Counters and Thresholds

A common guideline:

- Use LINE to track executed source code.
- Use BRANCH for critical conditional logic.
- Use METHOD or CLASS to track structural test breadth.
- Use COMPLEXITY when observing independent execution paths.

You do not need many rules upfront. You can start with bundle-level line coverage, then add branch coverage for high-risk logic.

### 6.3. Integrating check into the verify Target

Put check in its own target:

~~~xml
<target name="check-coverage" depends="test">
    <jacoco:check>
        <executiondata>
            <file file="${coverage.exec}"/>
        </executiondata>
        <rules>
            <rule element="BUNDLE">
                <limits>
                    <limit counter="LINE"
                           value="COVEREDRATIO"
                           minimum="0.80"/>
                </limits>
            </rule>
        </rules>
    </jacoco:check>
</target>
~~~

Then a verify target can depend on both report and check:

~~~xml
<target name="verify" depends="report,check-coverage">
    <echo message="Tests and coverage rules passed"/>
</target>
~~~

If thresholds are not met, jacoco:check fails the verify step according to task rules. CI pipelines can rely on Ant's exit code to block packaging or release.

## 7. Merging Multiple Execution Data Files with jacoco:merge

A project may run tests across multiple suites, modules, or processes. When each run produces a .exec file, use jacoco:merge to combine data before generating reports.

Example:

~~~xml
<jacoco:merge destfile="build/coverage/all-tests.exec">
    <fileset dir="build/coverage/parts">
        <include name="*.exec"/>
    </fileset>
</jacoco:merge>
~~~

In this example:

- build/coverage/parts holds the input execution data files.
- destfile is the merged output file.
- Report and check can read the merged file.

Generating a report from merged data:

~~~xml
<jacoco:report>
    <executiondata>
        <file file="build/coverage/all-tests.exec"/>
    </executiondata>

    <structure name="All Test Suites">
        <classfiles>
            <fileset dir="build/classes"/>
        </classfiles>
        <sourcefiles encoding="UTF-8">
            <fileset dir="src/main/java"/>
        </sourcefiles>
    </structure>

    <html destdir="build/reports/jacoco/merged"/>
</jacoco:report>
~~~

Do not include the output file itself in the merge input fileset. Separate the partial data directory from the merged output file to avoid unintentionally re-merging stale data.

## 8. Collecting Data from Long-Running JVMs with jacoco:dump

For standalone or long-running applications in a test environment, you can configure the JaCoCo agent in TCP server mode. After executing scenarios, the jacoco:dump task connects to the agent to retrieve execution data.

Example agent configuration when launching a standalone JVM:

~~~bash
java -javaagent:lib/jacocoagent.jar=output=tcpserver,address=127.0.0.1,port=6300,destfile=build/coverage/server.exec -jar app.jar
~~~

After the application has run the tests or scenarios being measured, Ant can fetch the data:

~~~xml
<jacoco:dump
    address="127.0.0.1"
    port="6300"
    destfile="build/coverage/server.exec"
    reset="true"/>
~~~

The dump task retrieves data from a running TCP agent. The port and address must match the agent configuration. If the JVM is not running or has not opened the TCP server, dump cannot connect.

TCP mode is useful for server applications or remote integration tests. For short test suites launched directly by Ant, jacoco:coverage is usually simpler.

## 9. Complete Example: Ant, JUnit, and JaCoCo

This section combines compilation, running tests, generating reports, and checking thresholds in one build file.

### 9.1. Project Structure

Assume the project has the following structure:

~~~text
coverage-demo/
├── build.xml
├── tools/
│   └── jacocoant.jar
├── lib/
│   ├── junit-4.13.2.jar
│   └── hamcrest-core-1.3.jar
├── src/
│   └── main/
│       └── java/
│           └── com/example/
│               └── Calculator.java
├── test/
│   └── java/
│       └── com/example/
│           └── CalculatorTest.java
└── build/
~~~

The lib directory contains the JUnit and Hamcrest JARs used in the example. tools/jacocoant.jar is the JaCoCo Ant integration compatible with the JDK version in use.

### 9.2. Application Code

File src/main/java/com/example/Calculator.java:

~~~java
package com.example;

public class Calculator {
    public int add(int a, int b) {
        return a + b;
    }

    public int divide(int a, int b) {
        if (b == 0) {
            throw new IllegalArgumentException("Divisor must not be zero");
        }
        return a / b;
    }
}
~~~

The class provides addition and division. The divide method has two branches: normal division and division by zero.

### 9.3. JUnit Test Code

File test/java/com/example/CalculatorTest.java:

~~~java
package com.example;

import org.junit.Test;

import static org.junit.Assert.assertEquals;

public class CalculatorTest {

    @Test
    public void addsTwoNumbers() {
        Calculator calculator = new Calculator();
        assertEquals(7, calculator.add(3, 4));
    }

    @Test
    public void dividesTwoNumbers() {
        Calculator calculator = new Calculator();
        assertEquals(4, calculator.divide(20, 5));
    }

    @Test(expected = IllegalArgumentException.class)
    public void rejectsDivisionByZero() {
        Calculator calculator = new Calculator();
        calculator.divide(10, 0);
    }
}
~~~

Tests verify addition, division, and the error case. Both branches in divide are executed.

### 9.4. Complete Build File

File build.xml:

~~~xml
<project name="coverage-demo"
         default="verify"
         basedir="."
         xmlns:jacoco="antlib:org.jacoco.ant">

    <property name="src.dir" location="src/main/java"/>
    <property name="test.src.dir" location="test/java"/>
    <property name="classes.dir" location="build/classes"/>
    <property name="test.classes.dir" location="build/test-classes"/>
    <property name="reports.dir" location="build/reports"/>
    <property name="coverage.dir" location="build/coverage"/>
    <property name="coverage.exec" location="${coverage.dir}/tests.exec"/>

    <property name="jacoco.ant.jar" location="tools/jacocoant.jar"/>
    <property name="junit.jar" location="lib/junit-4.13.2.jar"/>
    <property name="hamcrest.jar" location="lib/hamcrest-core-1.3.jar"/>

    <taskdef uri="antlib:org.jacoco.ant"
             resource="org/jacoco/ant/antlib.xml">
        <classpath>
            <pathelement location="${jacoco.ant.jar}"/>
        </classpath>
    </taskdef>

    <taskdef name="junit"
             classname="org.apache.tools.ant.taskdefs.optional.junit.JUnitTask">
        <classpath>
            <pathelement location="${ant.home}/lib/ant-junit.jar"/>
            <pathelement location="${junit.jar}"/>
        </classpath>
    </taskdef>

    <path id="test.classpath">
        <pathelement location="${classes.dir}"/>
        <pathelement location="${test.classes.dir}"/>
        <pathelement location="${junit.jar}"/>
        <pathelement location="${hamcrest.jar}"/>
    </path>

    <target name="clean">
        <delete dir="build"/>
    </target>

    <target name="prepare">
        <mkdir dir="${classes.dir}"/>
        <mkdir dir="${test.classes.dir}"/>
        <mkdir dir="${coverage.dir}"/>
        <mkdir dir="${reports.dir}/tests"/>
        <mkdir dir="${reports.dir}/jacoco"/>
    </target>

    <target name="compile" depends="prepare">
        <javac
            srcdir="${src.dir}"
            destdir="${classes.dir}"
            encoding="UTF-8"
            debug="true"
            includeantruntime="false"/>
    </target>

    <target name="compile-tests" depends="compile">
        <javac
            srcdir="${test.src.dir}"
            destdir="${test.classes.dir}"
            encoding="UTF-8"
            debug="true"
            includeantruntime="false">
            <classpath refid="test.classpath"/>
        </javac>
    </target>

    <target name="test" depends="compile-tests">
        <jacoco:coverage destfile="${coverage.exec}" append="false">
            <junit
                fork="true"
                forkmode="once"
                printsummary="yes"
                haltonfailure="true">
                <classpath refid="test.classpath"/>
                <formatter type="plain"/>
                <batchtest todir="${reports.dir}/tests">
                    <fileset dir="${test.classes.dir}">
                        <include name="**/*Test.class"/>
                    </fileset>
                </batchtest>
            </junit>
        </jacoco:coverage>
    </target>

    <target name="report" depends="test">
        <jacoco:report>
            <executiondata>
                <file file="${coverage.exec}"/>
            </executiondata>

            <structure name="Coverage Demo">
                <classfiles>
                    <fileset dir="${classes.dir}"/>
                </classfiles>
                <sourcefiles encoding="UTF-8">
                    <fileset dir="${src.dir}"/>
                </sourcefiles>
            </structure>

            <html destdir="${reports.dir}/jacoco/html"/>
            <xml destfile="${reports.dir}/jacoco/jacoco.xml"/>
            <csv destfile="${reports.dir}/jacoco/jacoco.csv"/>
        </jacoco:report>
    </target>

    <target name="check-coverage" depends="test">
        <jacoco:check>
            <executiondata>
                <file file="${coverage.exec}"/>
            </executiondata>
            <rules>
                <rule element="BUNDLE">
                    <limits>
                        <limit counter="LINE"
                               value="COVEREDRATIO"
                               minimum="0.80"/>
                        <limit counter="BRANCH"
                               value="COVEREDRATIO"
                               minimum="0.70"/>
                    </limits>
                </rule>
            </rules>
        </jacoco:check>
    </target>

    <target name="verify" depends="report,check-coverage">
        <echo message="Tests passed and coverage thresholds were met."/>
    </target>

</project>
~~~

A few details to note:

- The JaCoCo taskdef must point to the exact Ant integration JAR.
- The JUnit taskdef requires ant-junit.jar and JUnit on Ant's classpath.
- The test runtime classpath includes application classes, test classes, JUnit, and Hamcrest.
- JaCoCo wraps the JUnit task; JUnit is forked so the agent runs inside the test-execution JVM.
- Report analyzes build/classes rather than counting test classes as application coverage scope.
- Check uses the same execution data file as report.
- verify depends on report and check. Because test is a shared dependency, Ant only executes it once within the same build invocation.

If Ant is installed with the JUnit task already built in, adjust taskdef to match the environment. JAR paths in the example must also match actual library versions.

### 9.5. Running the Build

In the directory containing build.xml:

~~~bash
ant clean
ant
~~~

The default target is verify, so Ant will:

1. Create output directories.
2. Compile application code.
3. Compile test code.
4. Run JUnit in a JVM monitored by JaCoCo.
5. Write build/coverage/tests.exec.
6. Generate HTML, XML, and CSV reports.
7. Verify line and branch coverage against thresholds.

After a successful run, open:

~~~text
build/reports/jacoco/html/index.html
~~~

If coverage is below the threshold, the check task reports a violation and the verify target does not complete successfully. You can open the HTML report to see which packages, classes, methods, or lines were not executed by tests.

Targets can also be invoked individually:

~~~bash
ant compile
ant test
ant report
ant check-coverage
ant verify
~~~

Invoking ant report runs its test dependency first if execution data has not been generated in that build run. Invoking ant check-coverage also requires test first.

## 10. Filtering Class Scope in Reports

A real project may contain generated code, adapter classes, test code, or libraries packaged together in the output directory. You usually only want to measure application code maintained by the development team.

You can restrict class files in report using fileset:

~~~xml
<classfiles>
    <fileset dir="${classes.dir}">
        <include name="com/example/service/**/*.class"/>
        <include name="com/example/domain/**/*.class"/>
        <exclude name="**/generated/**"/>
        <exclude name="**/*Config.class"/>
    </fileset>
</classfiles>
~~~

This fileset determines which class files are included in report analysis. If a class is excluded from the report, its coverage is also omitted from that report's scope.

Additionally, the JaCoCo agent has includes and excludes filters controlling which classes get instrumented. Only use agent filters when you need to reduce collection scope or avoid instrumenting specific classes. Do not exclude classes from reports solely to inflate percentages without documenting the measurement scope.

## 11. Common Issues

### 11.1. jacoco:coverage Task Not Found

Common causes:

- Incorrect jacocoant.jar path.
- taskdef not declared.
- Mismatched antlib:org.jacoco.ant namespace.
- JaCoCo JAR incompatible with the Ant/JDK environment.

Check that the JAR file exists and taskdef is declared at the project level before invoking the task.

### 11.2. No .exec File Produced

Check:

- Whether the task is wrapped inside jacoco:coverage.
- Whether the execution JVM is forked.
- Whether destfile points to an existing or creatable directory.
- Whether the JVM terminates normally to write data when using dump-on-exit mode.
- Whether tests actually run inside the process monitored by JaCoCo.

If tests run in a non-forked process or are launched by a tool outside the coverage task's scope, the agent may not collect data as expected.

### 11.3. Report Shows No Coverage Data

An empty .exec file or mismatched classes can cause the report to display no useful coverage. Verify that tests call application code, the correct execution data file is passed to report, and class files match the tested bytecode.

### 11.4. Report Shows Classes Without Source Lines

The report needs matching source files to display source lines. Check sourcefiles paths, encoding, and source directory structure.

Line coverage also requires debug information in bytecode. When compiling with Ant javac, you can enable debug="true" to preserve the necessary debug metadata.

### 11.5. Class Files Do Not Match Execution Data

If code is recompiled after tests run, old execution data may not match the new bytecode. Run clean, compile, test, and report in the proper order within the same build.

### 11.6. Tests Fail Yet Execution Data Exists

JaCoCo can record instructions executed before a test fails. That does not mean the test suite passed. Always let the test framework report errors and configure Ant to halt the build on test failure, such as with haltonfailure="true" and appropriate failonerror settings.

Coverage only describes executed code; it does not confirm passing assertions.

### 11.7. Coverage Varies Across Runs

Possible causes:

- Tests are run in different subsets.
- Non-deterministic or order-dependent tests.
- Old .exec data appended to a new file.
- Classes compiled differently between test and report.
- Part of the tests running in an uninstrumented JVM.

Use clean or create a separate execution data file per build to keep data provenance clear. When merging multiple test runs, use jacoco:merge and document the input data scope.

### 11.8. Check Fails Even Though Report Was Generated

Report and check are separate tasks. Report creates outputs to inspect; check enforces rules and can fail the build. Check the minimum, counter, element, and execution data used by check.

COVEREDRATIO uses decimals from 0 to 1. For instance, 85% is 0.85, not 85.

## 12. Integrating JaCoCo into CI

In a CI pipeline, coverage is typically a step after tests complete and before packaging or releasing.

A sensible order:

~~~text
Checkout
   |
   v
Clean
   |
   v
Compile
   |
   v
Run tests + JaCoCo
   |
   v
Generate reports
   |
   v
Check coverage threshold
   |
   v
Package / Publish
~~~

Example target:

~~~xml
<target name="ci" depends="verify">
    <jar destfile="build/dist/application.jar"
         basedir="${classes.dir}"/>
</target>
~~~

If verify fails due to tests or coverage, Ant does not proceed to finish the ci target successfully. This prevents packaging artifacts when test quality falls below agreed standards.

Store HTML reports as artifacts so the team can open and inspect details. XML reports are commonly useful for CI systems to ingest and display coverage trends.

To compare across runs, keep class file selection, source file selection, test suites, and thresholds stable. If measurement scope changes, document it clearly to avoid comparing two ratios computed from different code sets.

## 13. Setting Appropriate Coverage Thresholds

No single percentage fits every project. When setting thresholds, consider:

- Criticality of the module.
- Complexity and risk of the logic.
- Testability of external dependencies.
- Proportion of generated code or integration glue code.
- Current coverage level and incremental improvement capacity.

For a legacy codebase with low coverage, you can set an initial threshold near the current level and raise it gradually as tests are added. For new modules, higher thresholds can be set from the start.

Combine line coverage and branch coverage for critical logic. When a branch is unexecuted, treat it as a prompt to add tests or evaluate whether that branch can be removed.

Do not alter or delete logic merely to hit a coverage percentage. JaCoCo's goal is to provide evidence of execution scope to guide decisions on improving tests.

## 14. Key Takeaways

- **JaCoCo** measures bytecode coverage in the JVM; JUnit remains the framework for executing and asserting tests.
- **jacoco:coverage** wraps tasks like java or junit to collect data in a forked JVM.
- **Execution data (.exec)** stores execution info used by report, check, or merge.
- **jacoco:report** creates HTML, XML, and CSV reports from execution data, class files, and source files.
- **jacoco:check** enforces coverage thresholds and fails the build on violations.
- **jacoco:merge** combines data from multiple test runs; **jacoco:dump** fetches data from a running TCP agent.
- Commonly used counters are INSTRUCTION, LINE, BRANCH, COMPLEXITY, METHOD, and CLASS.
- COVEREDRATIO uses a 0 to 1 scale; 80% is declared as 0.80.
- Class files used for report generation must match the tested bytecode; sourcefiles enable source line display.
- High coverage alone does not prove tests are good or the program is correct. Inspect uncovered lines and branches alongside assertions and business risks.

Combining JaCoCo with Ant lets you automate coverage collection, publish reports for developers, and enforce quality thresholds directly inside the build process.