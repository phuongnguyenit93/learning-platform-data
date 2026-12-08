# Running JUnit 3 or JUnit 4 with the junit Task in Apache Ant

Apache Ant provides the `<junit>` task to run tests written with JUnit directly inside a buildfile. This task supports both JUnit 3 style based on `junit.framework.TestCase` and JUnit 4 based on annotations such as `@Test`. It can run a single test class or scan a set of test classes by pattern, generate reports, and decide whether the build should continue when a test fails.

To use this task, the project must prepare the appropriate JUnit library and Ant optional task library, compile test sources, and declare a classpath containing application classes, test classes, and JUnit.

## 1. Where do JUnit 3 and JUnit 4 differ?

Both JUnit 3 and JUnit 4 provide assertions to check results, but the way test classes are organized differs.

### 1.1. JUnit 3: extending TestCase and naming test methods

JUnit 3 uses the `junit.framework.TestCase` class. A test class typically extends TestCase and test methods have names starting with `test`.

Example:

~~~java
package com.example;

import junit.framework.TestCase;

public class CalculatorTest extends TestCase {

    public void testAdd() {
        assertEquals(5, Calculator.add(2, 3));
    }

    public void testSubtract() {
        assertEquals(3, Calculator.subtract(7, 4));
    }
}
~~~

Common characteristics of JUnit 3:

- Test class extends `TestCase`.
- Test methods are `public`, take no parameters, and have names starting with `test`.
- `setUp()` can be used to prepare data before each test and `tearDown()` to release resources after each test.
- Test suites can be created using a static `suite()` method.

Example using setUp and tearDown:

~~~java
public class CalculatorTest extends TestCase {
    private Calculator calculator;

    @Override
    protected void setUp() throws Exception {
        super.setUp();
        calculator = new Calculator();
    }

    public void testAdd() {
        assertEquals(9, calculator.add(4, 5));
    }

    @Override
    protected void tearDown() throws Exception {
        calculator = null;
        super.tearDown();
    }
}
~~~

### 1.2. JUnit 4: using annotations

JUnit 4 adds annotations to mark tests and lifecycle methods. Test classes are not required to extend TestCase.

~~~java
package com.example;

import org.junit.Test;
import static org.junit.Assert.assertEquals;

public class CalculatorJUnit4Test {

    @Test
    public void addsTwoNumbers() {
        assertEquals(5, Calculator.add(2, 3));
    }

    @Test
    public void subtractsTwoNumbers() {
        assertEquals(3, Calculator.subtract(7, 4));
    }
}
~~~

Commonly used annotations:

| Annotation | Role |
|---|---|
| `@Test` | Marks a test method |
| `@Before` | Runs before each test method |
| `@After` | Runs after each test method |
| `@BeforeClass` | Runs once before tests in the class |
| `@AfterClass` | Runs once after tests in the class |
| `@Ignore` | Temporarily skips a test or test class |
| `@RunWith` | Selects a custom JUnit runner |

JUnit 4 also supports JUnit 3 classes that extend TestCase. Ant can run pure annotation-based JUnit 4 tests without needing to wrap them with `JUnit4TestAdapter`.

## 2. Preparing libraries for the junit task

The `<junit>` task is an Ant optional task and depends on external libraries. You need:

- `ant-junit.jar`: contains Ant's JUnit integration.
- `junit.jar`: JUnit library matching the test version being used.
- Other dependencies of the chosen JUnit version, if any; for example, JUnit 4.13.2 is typically used with Hamcrest.

There are several ways to provide these JARs to Ant:

1. Place both `ant-junit.jar` and the JUnit JAR in the `ANT_HOME/lib` directory.
2. Add both JARs to the environment classpath or use the `-lib` option when invoking Ant.
3. Declare the classpath in the buildfile's `taskdef` section so Ant loads the optional task.
4. Starting from Ant 1.7, you can keep `ant-junit.jar` in its default location in `ANT_HOME/lib` and put the JUnit JAR in a nested classpath inside the `<junit>` task.

Example invoking Ant with additional libraries:

~~~bash
ant -lib lib/ant-junit.jar -lib lib/junit-4.13.2.jar test
~~~

File names and paths should be adjusted to the actual library versions. If using JUnit 4.13.2 and Hamcrest-based assertion APIs are needed, include the corresponding Hamcrest JAR on the test classpath.

**Distinguishing the two classpaths:** Ant must be able to find the task implementation `ant-junit.jar` to recognize the `<junit>` element; meanwhile, the nested classpath inside the task provides JUnit and the classes tests need at runtime. When using fork, that classpath is also passed to the child JVM as configured by the task.

If Ant reports that it does not recognize the `junit` task, check `ant-junit.jar`. If the task runs but reports that `org.junit.Test` or `junit.framework.TestCase` cannot be found, check the JUnit JAR on the test classpath.

## 3. Preparing directory structure and classpath

A Java project can organize sources and tests as follows:

~~~text
inventory/
├── build.xml
├── lib/
│   ├── junit-4.13.2.jar
│   └── hamcrest-core-1.3.jar
├── src/
│   ├── main/
│   │   └── java/
│   │       └── com/example/Calculator.java
│   └── test/
│       └── java/
│           └── com/example/
│               ├── CalculatorTest.java
│               └── CalculatorJUnit4Test.java
└── build/
    ├── classes/
    ├── test-classes/
    └── reports/
~~~

Declaring properties and Paths:

~~~xml
<project name="inventory" default="test" basedir=".">
    <property name="src.main" location="src/main/java" />
    <property name="src.test" location="src/test/java" />
    <property name="build.main" location="build/classes" />
    <property name="build.test" location="build/test-classes" />
    <property name="reports.dir" location="build/reports/junit" />
    <property name="junit.jar" location="lib/junit-4.13.2.jar" />
    <property name="hamcrest.jar" location="lib/hamcrest-core-1.3.jar" />

    <path id="test.compile.classpath">
        <pathelement location="${build.main}" />
        <pathelement location="${junit.jar}" />
        <pathelement location="${hamcrest.jar}" />
    </path>

    <path id="test.runtime.classpath">
        <pathelement location="${build.main}" />
        <pathelement location="${build.test}" />
        <pathelement location="${junit.jar}" />
        <pathelement location="${hamcrest.jar}" />
    </path>
</project>
~~~

The test compile classpath needs:

- The application classes directory so tests can call the code under test.
- JUnit so the compiler recognizes TestCase, annotations, and assertions.
- Other libraries that tests or the application depend on.

The test runtime classpath also needs the directory containing compiled test classes. Separating the two Paths by purpose helps avoid confusion between compile-time and runtime.

## 4. Compiling application and test sources before running

The `<junit>` task runs already-compiled classes. Therefore, the build usually has a target to compile the application, a target to compile tests, and a target to run tests.

~~~xml
<target name="compile">
    <mkdir dir="${build.main}" />

    <javac srcdir="${src.main}"
           destdir="${build.main}"
           includeantruntime="false"
           encoding="UTF-8" />
</target>

<target name="compile-test" depends="compile">
    <mkdir dir="${build.test}" />

    <javac srcdir="${src.test}"
           destdir="${build.test}"
           includeantruntime="false"
           encoding="UTF-8">
        <classpath refid="test.compile.classpath" />
    </javac>
</target>
~~~

The compile-test target depends on compile, so application code is compiled first. Then, javac compiles tests with a classpath containing application classes and JUnit libraries.

If tests use other libraries, add those JARs to the appropriate Path. For multi-module projects, the classpath also needs to include the outputs of modules referenced by tests.

## 5. Running a single test class using the nested test element

The `<junit>` task can run a specific test class using the nested `<test>` element.

~~~xml
<target name="test-one" depends="compile-test">
    <mkdir dir="${reports.dir}" />

    <junit fork="true"
           printsummary="yes"
           haltonfailure="yes">
        <classpath refid="test.runtime.classpath" />

        <formatter type="plain" usefile="false" />
        <formatter type="xml" />

        <test name="com.example.CalculatorJUnit4Test"
              todir="${reports.dir}" />
    </junit>
</target>
~~~

In this example:

- `fork="true"` runs tests in a separate JVM.
- `printsummary="yes"` prints a short summary.
- `haltonfailure="yes"` fails the build if there is a test failure or error.
- `classpath` provides application classes, test classes, and required libraries.
- The plain formatter displays results on the console because `usefile="false"`.
- The XML formatter generates reports readable by CI or other tools.
- `test` specifies the fully qualified name of the test class.

If you want to run JUnit 3, you can change the class name to `com.example.CalculatorTest`. The same task can run JUnit 3 or JUnit 4 classes as long as the classpath and test structure match.

## 6. Running multiple tests with batchtest

When a project has many test classes, declaring each `<test>` individually gets verbose. The nested `<batchtest>` element lets Ant collect tests from one or more resource collections, usually a FileSet.

~~~xml
<target name="test-all" depends="compile-test">
    <mkdir dir="${reports.dir}" />

    <junit fork="true"
           printsummary="yes"
           haltonfailure="yes"
           haltonerror="yes">
        <classpath refid="test.runtime.classpath" />

        <formatter type="plain" usefile="false" />
        <formatter type="xml" />

        <batchtest todir="${reports.dir}">
            <fileset dir="${build.test}">
                <include name="**/*Test.class" />
                <exclude name="**/Abstract*Test.class" />
            </fileset>
        </batchtest>
    </junit>
</target>
~~~

Ant scans the build.test directory, finds classes matching the pattern, and converts them into test class names to run. The `**/*Test.class` pattern usually fits test naming conventions.

For example, the FileSet might find:

- `com/example/CalculatorTest.class`
- `com/example/CalculatorJUnit4Test.class`
- `com/example/service/OrderServiceTest.class`

Do not include utility classes or abstract non-test classes in the scan set. Use explicit includes/excludes to prevent Ant from trying to run classes that contain no tests.

### 6.1. Combining test and batchtest

A single `<junit>` task can contain both nested `<test>` and `<batchtest>` elements. This is useful when you want to run certain special classes individually while scanning the remaining tests.

Example:

~~~xml
<junit fork="true" printsummary="yes">
    <classpath refid="test.runtime.classpath" />
    <formatter type="plain" usefile="false" />

    <test name="com.example.SmokeTest" todir="${reports.dir}" />

    <batchtest todir="${reports.dir}">
        <fileset dir="${build.test}">
            <include name="**/*Test.class" />
            <exclude name="**/SmokeTest.class" />
        </fileset>
    </batchtest>
</junit>
~~~

Here, SmokeTest is run individually, while batchtest runs the other classes. Exclude SmokeTest from the FileSet to avoid running it twice.

## 7. Configuring formatters and reports

Formatters determine how test results are presented. Ant has built-in formatters:

| Formatter | Content |
|---|---|
| plain | Text report with statistics and error details |
| brief | Shows details only for failing tests |
| xml | XML report suitable for CI tools and automated processing |
| failure | Collects failing tests to generate a class that can be rerun, since Ant 1.8.0 |

Example using plain to console and XML to files:

~~~xml
<junit fork="true" printsummary="yes">
    <classpath refid="test.runtime.classpath" />

    <formatter type="plain" usefile="false" />
    <formatter type="xml" />

    <batchtest todir="${reports.dir}">
        <fileset dir="${build.test}">
            <include name="**/*Test.class" />
        </fileset>
    </batchtest>
</junit>
~~~

If `usefile="false"` is not set, the formatter writes results to a file by default. With the XML formatter, Ant creates a report for each test class in the todir directory.

Useful attributes:

- `printsummary`: prints short statistics for each testcase; can use `on`, `off`, or `withOutAndErr`.
- `showoutput`: sends test output to Ant's log in addition to passing it to formatters.
- `outputtoformatters`: controls whether test output is sent to formatters.
- `todir`: directory storing reports for a test or batchtest.
- `outfile`: base name of the result file for a specific test.

If tests print a lot of data via System.out or System.err, consider `showoutput="true"`. By default, test output is primarily sent to formatters and does not necessarily appear directly on the console.

## 8. Handling test failures and test errors

JUnit distinguishes assertion failures from errors raised during execution:

- **Failure:** an assertion did not hold, e.g., actual result differed from expected result.
- **Error:** the test encountered an exception or error outside assertion results, such as an object initialization failure or environment error.

The `<junit>` task has the attributes:

| Attribute | Meaning | Default |
|---|---|---|
| haltonfailure | Stop build when a test fails; errors are also treated as failures | false |
| haltonerror | Stop build when an error occurs in a test | false |
| failureproperty | Set a property when a failure occurs; errors also count | Not set |
| errorproperty | Set a property when an error occurs | Not set |

For CI, you can configure it to stop immediately when a test fails:

~~~xml
<junit fork="true"
       haltonfailure="true"
       haltonerror="true"
       printsummary="yes">
    <classpath refid="test.runtime.classpath" />
    <formatter type="plain" usefile="false" />
    <batchtest todir="${reports.dir}">
        <fileset dir="${build.test}">
            <include name="**/*Test.class" />
        </fileset>
    </batchtest>
</junit>
~~~

If you want to run additional cleanup or log collection steps before failing the build, do not halt immediately inside the task. Instead, set failureproperty and errorproperty:

~~~xml
<junit fork="true"
       haltonfailure="false"
       haltonerror="false"
       failureproperty="tests.failed"
       errorproperty="tests.errored">
    <classpath refid="test.runtime.classpath" />
    <formatter type="plain" usefile="false" />
    <batchtest todir="${reports.dir}">
        <fileset dir="${build.test}">
            <include name="**/*Test.class" />
        </fileset>
    </batchtest>
</junit>

<!-- Log collection or cleanup steps can be executed here. -->

<fail if="tests.failed"
      message="JUnit tests failed or produced errors." />
~~~

The failureproperty property is set when a failure occurs; errors are also counted as failures. errorproperty helps distinguish the error case separately. Because Ant properties are immutable, use a fresh property name for each run within the same project if you need to track results independently.

## 9. When should tests be forked?

By default, `fork="false"`: tests run in Ant's JVM. Set `fork="true"` to run in a separate JVM.

Forking is useful when:

- Tests or test libraries might call System.exit() or Runtime.exit().
- You want to isolate static state or system property changes between runs.
- You need to set a timeout or memory limit for the test JVM.
- You want to choose the JVM running tests using the jvm attribute.
- A test might hang or crash the JVM.

Example:

~~~xml
<junit fork="true"
       jvm="java"
       maxmemory="1024m"
       timeout="120000"
       printsummary="yes">
    <classpath refid="test.runtime.classpath" />
    <formatter type="plain" usefile="false" />
    <test name="com.example.SlowIntegrationTest"
          todir="${reports.dir}" />
</junit>
~~~

In the example, the test JVM has a maximum heap limit of 1 GB and a timeout of 120,000 ms. Timeout only takes effect when fork=true.

The `forkmode` attribute controls how many JVMs are created when forking:

- `perTest`: creates a separate JVM for each test class; this is the default.
- `perBatch`: creates a JVM for each batchtest and one JVM for individually declared tests.
- `once`: attempts to use a single JVM for all tests with compatible settings.

Even when choosing once, Ant may still have to create multiple JVMs if tests have differing settings for error/failure handling or filtertrace. If using threads to run in parallel, tests must be forked with an appropriate forkmode; the threads capability has been available since Ant 1.9.4.

Forking incurs JVM startup overhead. For fast and simple tests, running in Ant's JVM can be faster; for tests requiring isolation, timeouts, or memory control, forking is usually safer.

## 10. Complete example: compiling and running both JUnit 3 and JUnit 4

The following buildfile illustrates a simple pipeline:

~~~xml
<project name="calculator" default="test" basedir=".">
    <property name="src.main" location="src/main/java" />
    <property name="src.test" location="src/test/java" />
    <property name="build.main" location="build/classes" />
    <property name="build.test" location="build/test-classes" />
    <property name="reports.dir" location="build/reports/junit" />
    <property name="junit.jar" location="lib/junit-4.13.2.jar" />
    <property name="hamcrest.jar" location="lib/hamcrest-core-1.3.jar" />

    <path id="test.compile.classpath">
        <pathelement location="${build.main}" />
        <pathelement location="${junit.jar}" />
        <pathelement location="${hamcrest.jar}" />
    </path>

    <path id="test.runtime.classpath">
        <pathelement location="${build.main}" />
        <pathelement location="${build.test}" />
        <pathelement location="${junit.jar}" />
        <pathelement location="${hamcrest.jar}" />
    </path>

    <target name="clean">
        <delete dir="build" />
    </target>

    <target name="compile">
        <mkdir dir="${build.main}" />
        <javac srcdir="${src.main}"
               destdir="${build.main}"
               includeantruntime="false"
               encoding="UTF-8" />
    </target>

    <target name="compile-test" depends="compile">
        <mkdir dir="${build.test}" />
        <javac srcdir="${src.test}"
               destdir="${build.test}"
               includeantruntime="false"
               encoding="UTF-8">
            <classpath refid="test.compile.classpath" />
        </javac>
    </target>

    <target name="test" depends="compile-test">
        <mkdir dir="${reports.dir}" />

        <junit fork="true"
               printsummary="yes"
               haltonfailure="yes"
               haltonerror="yes">
            <classpath refid="test.runtime.classpath" />

            <formatter type="plain" usefile="false" />
            <formatter type="xml" />

            <batchtest todir="${reports.dir}">
                <fileset dir="${build.test}">
                    <include name="**/*Test.class" />
                    <exclude name="**/Abstract*Test.class" />
                </fileset>
            </batchtest>
        </junit>
    </target>
</project>
~~~

Before running, ensure:

- `ant-junit.jar` and the JUnit JAR can be loaded by Ant.
- JUnit and Hamcrest JARs match the test version being used.
- Application code has been compiled into build/classes.
- Test code is compiled into build/test-classes.

Run the entire workflow:

~~~bash
ant clean test
~~~

Ant deletes old outputs, compiles the application, compiles tests, then scans test classes and runs them. Plain text results appear on the console; XML reports are written into build/reports/junit.

If you only want to run one test class, replace batchtest with:

~~~xml
<test name="com.example.CalculatorJUnit4Test"
      todir="${reports.dir}" />
~~~

## 11. JUnit 3/4 and JUnit 5

The `<junit>` task is designed for JUnit 3 and JUnit 4. It supports pure annotation-based JUnit 4 tests, but is not a runner for JUnit 5's JUnit Platform.

If a project uses JUnit 5 (Jupiter), look at Ant's `<junitlauncher>` task, added in Ant 1.10.3. Do not try to put the JUnit 5 engine into the `<junit>` task and expect the task to automatically run `org.junit.jupiter.api.Test` annotations.

For projects using JUnit 3 or JUnit 4, the `<junit>` task remains the direct way to integrate with Ant. If migrating to JUnit 5, plan separate runner and dependency changes.

## 12. Common errors

### 12.1. Ant does not recognize the junit task

The error is usually because `ant-junit.jar` has not been added to Ant's classpath. Put the JAR into ANT_HOME/lib, use -lib, or declare a taskdef with the appropriate classpath.

### 12.2. junit.framework.TestCase or org.junit.Test not found

The task was loaded, but the JUnit JAR is missing from the appropriate classpath. Check the nested classpath of `<junit>` and the test compilation classpath.

### 12.3. Tests are not found in batchtest

Check the actual todir/FileSet directory, include pattern, and `.class` file names. Batchtest must scan compiled outputs, not an empty directory or mistakenly the source code directory.

### 12.4. Test class is found but reports NoClassDefFoundError

The test runtime classpath is missing application classes or libraries that the tests depend on. Add the application output and required JARs to test.runtime.classpath.

### 12.5. Test failure does not fail the build

By default, haltonfailure and haltonerror are off. Set them to true if you want the task to stop the build immediately when tests fail; or use failureproperty/errorproperty and the fail task in a later step.

### 12.6. Test output does not appear on the console

By default, output is sent to formatters and is not necessarily written to Ant's log. Use an appropriate formatter, usefile="false", or showoutput="true" if you need to see output directly.

### 12.7. Test calls System.exit and terminates Ant

Run tests in a separate JVM using fork="true" so calling System.exit does not terminate the JVM orchestrating the build.

## 13. Best practices

- **Separate test sources and outputs.** Use src/test/java and build/test-classes to avoid mixing test code with application artifacts.
- **Manage JUnit dependencies explicitly.** Provide ant-junit.jar to Ant and the JUnit JAR to the test classpath.
- **Use naming conventions for classes.** Names like *Test help batchtest select test classes easily.
- **Use test for one class and batchtest for multiple classes.** Choose the scope matching the run's purpose.
- **Generate XML reports in CI.** Use formatter type="xml" and a stable todir directory.
- **Enable haltonfailure for pipelines needing strict results.** If cleanup is needed after tests, use failureproperty/errorproperty and fail at the end.
- **Fork when isolation is needed.** Use fork for System.exit, timeouts, heap limits, or isolated test environments.
- **Do not scan all classes in output.** Use include/exclude to avoid running helpers or abstract test classes.
- **Keep compile and runtime classpaths synchronized.** Tests can compile successfully yet still fail at runtime if dependencies are missing.
- **Use the right runner for the JUnit generation.** The junit task is for JUnit 3/4; JUnit 5 needs a JUnit Platform runner such as junitlauncher.

## 14. Conclusion

Apache Ant's `<junit>` task can run both JUnit 3 tests extending `TestCase` and JUnit 4 tests using the `@Test` annotation. To use it, Ant must be able to load `ant-junit.jar`, tests need the JUnit JAR on the classpath, and both application code and test code must be compiled before running.

Use the nested `<test>` element to run a single class, or `<batchtest>` to scan multiple classes by pattern. Formatters generate plain text or XML reports; haltonfailure, haltonerror, and the corresponding properties control how the build reacts to results. Choose fork when a separate JVM, timeout, or memory limit is needed. For JUnit 5, use the appropriate JUnit Platform task instead of the traditional junit task.

## References

- [Apache Ant JUnit Task](https://ant.apache.org/manual/Tasks/junit.html)
- [Apache Ant JUnitLauncher Task](https://ant.apache.org/manual/Tasks/junitlauncher.html)
- [JUnit 4.13.2 Documentation](https://junit.org/junit4/)
- [JUnit 4.13.2 API](https://junit.org/junit4/javadoc/4.13.2/)
