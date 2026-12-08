# Designing compile-test and test targets with separate outputs

In a Java project, application source code and test source code serve two different purposes. Application code is packaged for running or distribution; test code is compiled to verify application behavior. If all `.class` files are placed into the same directory, the build has difficulty distinguishing the main artifact from test code, the classpath can easily be misconfigured, and packaging might accidentally include tests.

Apache Ant lets you design the workflow as separate targets: `compile` compiles application code, `compile-test` compiles test code into a different directory, and `test` runs the compiled tests. This structure gives each step clear inputs, outputs, and dependencies, while allowing individual stages to be run separately during development or when investigating failures.

## 1. Why separate application code and test code outputs?

A Java project typically has two source groups:

- **Main source:** code that implements the application's functionality.
- **Test source:** test code, fixtures, and helper classes that serve only the verification process.

Example of a common directory structure:

```text
hello-ant/
├── build.xml
├── lib/
│   ├── main/
│   │   └── json-parser.jar
│   └── test/
│       ├── junit.jar
│       └── hamcrest.jar
├── src/
│   ├── main/
│   │   └── java/
│   │       └── com/acme/Calculator.java
│   └── test/
│       └── java/
│           └── com/acme/CalculatorTest.java
└── build/
    ├── classes/
    ├── test-classes/
    └── test-results/
```

We establish a convention of three output directories:

| Directory | Contents | Used in which step? |
|---|---|---|
| `build/classes` | Compiled classes from `src/main/java` | Running the application, compiling tests, packaging the product |
| `build/test-classes` | Compiled classes from `src/test/java` | Running tests |
| `build/test-results` | Test result reports, such as XML or plain text | Viewing results, archiving CI artifacts |

Separating directories provides the following benefits:

- Test files are not mixed with application classes.
- The release JAR can pull contents solely from `build/classes`.
- The test classpath can add JUnit and test libraries that the application runtime does not need.
- Test results can be deleted or regenerated without changing the source code structure.
- Targets clearly express the order of work and are easy to invoke individually in CI.

## 2. Distinguishing compile, compile-test, and test

The three targets have different responsibilities:

| Target | Work | Main output |
|---|---|---|
| `compile` | Compile application code | `build/classes` |
| `compile-test` | Compile test code after application code is ready | `build/test-classes` |
| `test` | Run compiled tests | Reports in `build/test-results` and build status |

The dependency flow is typically:

```mermaid
flowchart TD
    A["prepare: create output directories"] --> B["compile: compile main source"]
    B --> C["compile-test: compile test source"]
    C --> D["test: run tests"]
    D --> E["build/test-results: reports"]
```

In Ant, this relationship is expressed using `depends`:

```xml
<target name="compile" depends="prepare">
    <!-- Compile application code. -->
</target>

<target name="compile-test" depends="compile">
    <!-- Compile test code. -->
</target>

<target name="test" depends="compile-test">
    <!-- Run compiled tests. -->
</target>
```

When invoking `ant test`, Ant runs the dependent targets first in the required order. The user does not have to invoke each target manually. If you only want to check for compilation errors in tests, you can run `ant compile-test`; if you want to run tests, run `ant test`.

## 3. Preparing properties and output directories

First, declare shared paths at the top of `build.xml`:

```xml
<property name="src.main.dir" location="src/main/java"/>
<property name="src.test.dir" location="src/test/java"/>

<property name="build.dir" location="build"/>
<property name="classes.dir" location="${build.dir}/classes"/>
<property name="test.classes.dir" location="${build.dir}/test-classes"/>
<property name="test.results.dir" location="${build.dir}/test-results"/>

<property name="lib.main.dir" location="lib/main"/>
<property name="lib.test.dir" location="lib/test"/>
```

Properties allow paths to be managed centrally. If the `build` directory changes, the derived output directories will change accordingly.

The `prepare` target creates the necessary directories:

```xml
<target name="prepare">
    <mkdir dir="${classes.dir}"/>
    <mkdir dir="${test.classes.dir}"/>
    <mkdir dir="${test.results.dir}"/>
</target>
```

The `mkdir` task can also create parent directories that do not yet exist. Therefore, there is no need to create `build` separately before creating its subdirectories.

The `clean` target deletes all results from the previous build:

```xml
<target name="clean">
    <delete dir="${build.dir}"/>
</target>
```

After running `ant clean`, application classes, test classes, and old reports are all deleted. When the `prepare` target is invoked next, Ant recreates the empty directories.

## 4. Declaring separate classpaths for main and test

Application code and test code usually do not need the same set of libraries. Application code needs the application's runtime/compile dependencies; test code additionally needs testing libraries.

You can declare the following Paths:

```xml
<!-- Dependencies needed to compile application code. -->
<path id="main.compile.classpath">
    <fileset dir="${lib.main.dir}" includes="*.jar"/>
</path>

<!-- Dependencies needed to compile tests: application classes and main libraries. -->
<path id="test.compile.classpath">
    <pathelement location="${classes.dir}"/>
    <fileset dir="${lib.main.dir}" includes="*.jar"/>
    <fileset dir="${lib.test.dir}" includes="*.jar"/>
</path>

<!-- Test runtime: test classes, main classes, and all dependencies needed to run tests. -->
<path id="test.runtime.classpath">
    <pathelement location="${test.classes.dir}"/>
    <pathelement location="${classes.dir}"/>
    <fileset dir="${lib.main.dir}" includes="*.jar"/>
    <fileset dir="${lib.test.dir}" includes="*.jar"/>
</path>
```

Meaning:

- `main.compile.classpath` is used when compiling main code.
- `test.compile.classpath` allows the compiler to find application classes and JUnit APIs when compiling tests.
- `test.runtime.classpath` allows the runner to find test classes, application classes, and required libraries when executing tests.

If the project has many dependencies, manage them with Paths that have an `id` to avoid duplicating configuration. Only put test libraries on the test classpath; do not put JUnit on the application's runtime classpath if the application does not need that library.

## 5. The compile target: compiling application code

The `compile` target takes sources from `src/main/java` and writes classes into `build/classes`:

```xml
<target name="compile" depends="prepare">
    <javac srcdir="${src.main.dir}"
           destdir="${classes.dir}"
           encoding="UTF-8"
           includeantruntime="false">
        <classpath refid="main.compile.classpath"/>
    </javac>
</target>
```

Important attributes:

- `srcdir`: directory containing the source code to compile.
- `destdir`: directory that receives `.class` files.
- `encoding`: encoding of source files; for example, using UTF-8.
- `includeantruntime="false"`: do not automatically add Ant's runtime libraries to the application compilation classpath.
- Nested `<classpath>`: dependencies the compiler needs to locate referenced classes.

When running `ant compile`, the `prepare` target runs first to create the output directories, then `javac` compiles the Java files in the source tree. `.class` files are written into `build/classes`, preserving the package structure underneath this directory.

For example, the source:

```text
src/main/java/com/acme/Calculator.java
```

will produce:

```text
build/classes/com/acme/Calculator.class
```

## 6. The compile-test target: compiling tests into a separate directory

Test source typically references application classes and test framework APIs. Therefore, the test compile classpath must include:

1. `build/classes` to find application classes.
2. Main libraries required to resolve application dependencies.
3. JUnit or the testing framework and auxiliary libraries used by tests.

The `compile-test` target:

```xml
<target name="compile-test" depends="compile">
    <javac srcdir="${src.test.dir}"
           destdir="${test.classes.dir}"
           encoding="UTF-8"
           includeantruntime="false">
        <classpath refid="test.compile.classpath"/>
    </javac>
</target>
```

The key point is that `destdir` points to `${test.classes.dir}`, i.e., `build/test-classes`, not `build/classes`. The target depends on `compile`, so application code is compiled before the compiler processes tests.

Example test source:

```java
package com.acme;

import org.junit.Test;

import static org.junit.Assert.assertEquals;

public class CalculatorTest {

    @Test
    public void addsTwoNumbers() {
        Calculator calculator = new Calculator();
        assertEquals(5, calculator.add(2, 3));
    }
}
```

After `ant compile-test`, the test file is generated at:

```text
build/test-classes/com/acme/CalculatorTest.class
```

Meanwhile, `Calculator.class` remains in `build/classes/com/acme/Calculator.class`. Both sets of classes are separated, yet the test classpath can see both.

### 6.1. Why must compile-test run after compile?

Tests typically import and instantiate application classes. Without application classes present, the compiler may report `cannot find symbol` or `package ... does not exist`.

The relationship:

```xml
<target name="compile-test" depends="compile">
    ...
</target>
```

ensures the compile target runs first. There is no need to repeat the main `javac` task inside the test target; simply declare the dependency between targets.

## 7. The test target: running compiled tests

After test sources are compiled, the `test` target uses a runner to execute the test classes. In Ant, a traditional choice is the `<junit>` task.

This task is an optional task. The Ant environment needs the corresponding `ant-junit` component and a compatible JUnit library; the JARs required for testing must also be on the runtime classpath. The example below illustrates using the classic Ant JUnit task with JUnit 4-style tests.

```xml
<target name="test" depends="compile-test">
    <mkdir dir="${test.results.dir}"/>

    <junit fork="true"
           printsummary="yes"
           haltonerror="true"
           haltonfailure="true">
        <classpath refid="test.runtime.classpath"/>

        <formatter type="plain"/>
        <formatter type="xml"/>

        <batchtest todir="${test.results.dir}">
            <fileset dir="${test.classes.dir}">
                <include name="**/*Test.class"/>
            </fileset>
        </batchtest>
    </junit>
</target>
```

Explanation:

- `fork="true"`: runs tests in a child JVM, isolated from the JVM running Ant.
- `printsummary="yes"`: prints the test summary to the log.
- `haltonfailure="true"`: fails the target/build when an assertion/test failure occurs.
- `haltonerror="true"`: fails the target/build when a test raises an error as classified by the runner.
- `<classpath>`: provides test classes, application classes, and required libraries to the test runner.
- `<formatter type="plain"/>`: generates human-readable plain text results.
- `<formatter type="xml"/>`: generates XML reports that CI tools can parse.
- `<batchtest>`: runs multiple test classes selected from a FileSet.
- `todir`: directory to store test reports.
- `includes`: selects only classes whose names match `**/*Test.class`.

When invoking `ant test`, Ant executes `compile`, `compile-test`, and then runs tests. If a test fails and `haltonfailure` is enabled, the build ends with a failure status, preventing CI from mistakenly marking the job as successful.

### 7.1. Running a specific test class

When investigating a failure, sometimes you only want to run one test class instead of the entire test suite. You can create a dedicated target:

```xml
<target name="test-one" depends="compile-test">
    <junit fork="true" printsummary="yes" haltonerror="true" haltonfailure="true">
        <classpath refid="test.runtime.classpath"/>
        <formatter type="plain"/>

        <test name="com.acme.CalculatorTest"/>
    </junit>
</target>
```

Run:

```bash
ant test-one
```

The test name must be the fully qualified class name including its package. This target is useful when you want to rerun a failing test without running the whole suite.

### 7.2. Running tests by pattern

If test names follow a convention, a FileSet can select multiple test classes:

```xml
<batchtest todir="${test.results.dir}">
    <fileset dir="${test.classes.dir}">
        <include name="**/*Test.class"/>
        <exclude name="**/Abstract*Test.class"/>
    </fileset>
</batchtest>
```

The FileSet operates on the compiled classes directory, not the source directory. Therefore, `dir` must be `build/test-classes`. If mistakenly pointed to `src/test/java`, the `.class` pattern will not find the compiled test classes.

## 8. Complete buildfile: compile, compile-test, and test

The example below combines the properties, Paths, and targets presented above. The project structure assumes application libraries are in `lib/main`, and JUnit and test libraries are in `lib/test`.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="hello-ant-test" default="test" basedir=".">

    <!-- Source directories. -->
    <property name="src.main.dir" location="src/main/java"/>
    <property name="src.test.dir" location="src/test/java"/>

    <!-- Separate output directories. -->
    <property name="build.dir" location="build"/>
    <property name="classes.dir" location="${build.dir}/classes"/>
    <property name="test.classes.dir" location="${build.dir}/test-classes"/>
    <property name="test.results.dir" location="${build.dir}/test-results"/>

    <!-- Dependency directories. -->
    <property name="lib.main.dir" location="lib/main"/>
    <property name="lib.test.dir" location="lib/test"/>

    <!-- Compile classpath for application source. -->
    <path id="main.compile.classpath">
        <fileset dir="${lib.main.dir}" includes="*.jar"/>
    </path>

    <!-- Compile classpath for test source. -->
    <path id="test.compile.classpath">
        <pathelement location="${classes.dir}"/>
        <fileset dir="${lib.main.dir}" includes="*.jar"/>
        <fileset dir="${lib.test.dir}" includes="*.jar"/>
    </path>

    <!-- Runtime classpath for tests. -->
    <path id="test.runtime.classpath">
        <pathelement location="${test.classes.dir}"/>
        <pathelement location="${classes.dir}"/>
        <fileset dir="${lib.main.dir}" includes="*.jar"/>
        <fileset dir="${lib.test.dir}" includes="*.jar"/>
    </path>

    <target name="clean">
        <delete dir="${build.dir}"/>
    </target>

    <target name="prepare">
        <mkdir dir="${classes.dir}"/>
        <mkdir dir="${test.classes.dir}"/>
        <mkdir dir="${test.results.dir}"/>
    </target>

    <target name="compile" depends="prepare">
        <javac srcdir="${src.main.dir}"
               destdir="${classes.dir}"
               encoding="UTF-8"
               includeantruntime="false">
            <classpath refid="main.compile.classpath"/>
        </javac>
    </target>

    <target name="compile-test" depends="compile">
        <javac srcdir="${src.test.dir}"
               destdir="${test.classes.dir}"
               encoding="UTF-8"
               includeantruntime="false">
            <classpath refid="test.compile.classpath"/>
        </javac>
    </target>

    <target name="test" depends="compile-test">
        <junit fork="true"
               printsummary="yes"
               haltonerror="true"
               haltonfailure="true">
            <classpath refid="test.runtime.classpath"/>
            <formatter type="plain"/>
            <formatter type="xml"/>

            <batchtest todir="${test.results.dir}">
                <fileset dir="${test.classes.dir}">
                    <include name="**/*Test.class"/>
                </fileset>
            </batchtest>
        </junit>
    </target>

</project>
```

With this buildfile, the default target is `test`. Common commands:

```bash
# Delete all old outputs and reports
ant clean

# Compile only application code
ant compile

# Compile main and tests without running tests
ant compile-test

# Compile and run all selected tests
ant test

# Clean and rerun the entire workflow
ant clean test
```

## 9. Why separate outputs help prevent errors

If main and tests both write into `build/classes`, the following problems can appear:

- Test classes can accidentally be included in the release JAR if the `jar` task packages the entire directory.
- JUnit libraries might inadvertently be added to the application classpath.
- A leftover old test file could be discovered by the runner even though the test source was deleted.
- It becomes difficult to tell whether a class comes from application code or test code when investigating errors.
- Cleaning outputs or packaging each type of artifact separately becomes complicated.

When separating `build/classes` and `build/test-classes`, targets can use the exact classpath suited to their purpose. The packaging target only needs to pull contents from `build/classes`, while the test target uses both directories.

Example target that builds a JAR containing only application code:

```xml
<target name="jar" depends="compile">
    <mkdir dir="dist"/>
    <jar destfile="dist/hello-ant.jar" basedir="${classes.dir}"/>
</target>
```

The `jar` task does not read `build/test-classes`, so test code is not included in the application artifact.

## 10. Organizing test reports separately

Test results should also be kept separate from class outputs. For example:

```text
build/
├── classes/
├── test-classes/
└── test-results/
    ├── TEST-com.acme.CalculatorTest.xml
    └── TEST-com.acme.UserServiceTest.xml
```

XML reports can be read by CI to display passed, failed, errored test counts and execution time. Plain reports are useful when reading logs directly or when the task is configured to generate text files.

Test reports should be archived as CI artifacts even when tests fail, because they help developers see which tests ran and why they failed. Archiving artifacts is the pipeline's responsibility; the Ant target only generates report files in the configured directory.

### 10.1. Do not delete reports before CI collects them

The `clean` target deletes the entire `build` directory, including old reports. In a pipeline, the usual order is:

1. Run `ant clean test` to generate fresh outputs and reports.
2. Whether tests pass or fail, the pipeline collects `build/test-results` if the directory exists.
3. Only after artifacts are saved should the job clean the workspace according to CI policy.

If a script invokes `ant clean` again right after tests before CI collects reports, the newly generated XML files will be deleted.

## 11. JUnit configuration and limitations of the junit task

The `<junit>` task is an Ant optional task. To use it, the environment needs Ant JUnit support and a compatible JUnit library. When the task or library is missing, Ant may report an error that the task, runner, or JUnit class cannot be found.

The examples in this article use the classic Ant JUnit task and JUnit 4-style tests. Make sure the required JARs, such as JUnit and its corresponding auxiliary dependencies, are in `lib/test` or provided on an appropriate classpath.

JUnit 5 uses the JUnit Platform. For JUnit 5 projects, a compatible runner/launcher integration is needed, such as using a task or build tool supporting JUnit Platform; do not assume the classic `<junit>` configuration above automatically runs all Jupiter tests.

If a project does not use JUnit, the `compile-test` target can still compile test code for another framework; the `test` target needs to invoke the runner appropriate for that framework. The model of separate outputs and target dependencies remains the same.

## 12. Common errors and troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| `compile-test` reports application class not found | Test classpath is missing `build/classes` or compile target has not run | Check `depends="compile"` and `test.compile.classpath` |
| `org.junit...` not found when compiling tests | JUnit is not on the test compile classpath | Add JUnit and required dependencies to `lib/test` or the corresponding Path |
| Tests run but report `ClassNotFoundException` | Test runtime classpath is missing test/main classes or libraries | Check `test.runtime.classpath` |
| Test classes are not found | FileSet points to the wrong directory or pattern does not match | Point to `build/test-classes` and verify class names end with `Test.class` |
| Tests fail but build still succeeds | `haltonfailure` is not enabled or script masks Ant's exit code | Enable `haltonfailure="true"` and preserve the exit code |
| Old tests still run | Stale test outputs remain in `build/test-classes` | Run `ant clean test` or delete the test output directory separately before recompiling |
| Release JAR contains test classes | The jar task packages a shared output directory | Separate outputs and package only `build/classes` |
| `junit` task is not recognized | Missing optional Ant JUnit component or task configuration | Install/configure ant-junit and check the Ant environment |
| JUnit 5 tests do not run via classic configuration | Runner does not support JUnit Platform as configured | Use appropriate JUnit Platform integration |
| XML reports do not appear | No tests selected, test task did not run, or wrong report directory | Check FileSet, target dependencies, and `todir` |

### 12.1. Test compilation fails while main compilation succeeds

This usually indicates the error lies in the test source or test compile classpath. Check:

1. Is `src/test/java` the correct source directory?
2. Does `destdir` point to `build/test-classes`?
3. Does `test.compile.classpath` contain `build/classes`?
4. Are JUnit and test dependencies declared?
5. Do tests import a non-existent package or class?

Do not add test libraries to `main.compile.classpath` just to make `compile-test` work. Fix the test classpath properly.

### 12.2. Test compilation succeeds but test runtime fails

If tests compile but the runner cannot find classes, check `test.runtime.classpath`. Compile classpath and runtime classpath can differ; the compiler finding a class does not automatically make the test JVM find that class at runtime.

Ensure the runtime classpath contains:

- `build/test-classes`.
- `build/classes`.
- Application runtime dependencies.
- JUnit runner and required test dependencies.

### 12.3. Tests fail but CI stays green

If Ant prints a test failure message but the CI job is still marked successful, the target may not be propagating the failure outward or the script ran an additional successful command and lost the original exit code.

Use `haltonfailure="true"` and ensure the script/CI preserves the Ant command's exit code. In Bash, avoid letting `tee` mask Ant's exit code when using a pipeline; in PowerShell, read `$LASTEXITCODE` immediately after native executables.

## 13. Useful verification commands

```bash
# View targets with descriptions in the buildfile
ant -p

# Delete old outputs then compile application
ant clean compile

# Compile tests without running them
ant compile-test

# Run tests with more verbose logs
ant -verbose test

# Write build log to a file
ant -logfile build-test.log clean test
```

When checking an individual target, remember that it may pull in dependencies. For example, `ant test` still runs `compile-test`, then `compile`, then `prepare` if `depends` relationships are declared as in the example.

## 14. Principles for designing compile-test and test targets

- Use separate source directories for main and test.
- Write main classes to `build/classes` and test classes to `build/test-classes`.
- Store reports in a separate directory such as `build/test-results`.
- Declare `compile-test depends="compile"` so tests are compiled only after main.
- Declare `test depends="compile-test"` so the runner runs only after test compilation succeeds.
- Use separate compile classpaths for main and test; the test classpath adds the testing framework.
- Use a test runtime classpath that includes both test classes and main classes.
- Package only main outputs into the application artifact.
- Configure the runner so test failures fail the build.
- Keep test reports so CI can collect them after execution.
- Run clean when needed to ensure no stale classes or reports remain.
- Choose a runner compatible with the test framework version, especially when using JUnit 5.

## 15. Conclusion

Designing `compile-test` and `test` targets with separate outputs clearly separates application code, test code, and reports. The `compile` target writes main classes into `build/classes`; `compile-test` depends on `compile` and writes test classes into `build/test-classes`; `test` depends on `compile-test`, uses the test runtime classpath to run tests, and writes reports into `build/test-results`.

When targets and classpaths are organized this way, developers can compile or run tests stage by stage, avoid accidentally packaging test code, and provide clear reports and failure status to CI. This is the foundation for a repeatable and maintainable Java testing workflow in Ant.

## References

- [Apache Ant — Javac Task](https://ant.apache.org/manual/Tasks/javac.html)
- [Apache Ant — JUnit Task](https://ant.apache.org/manual/Tasks/junit.html)
- [JUnit 4 Documentation](https://junit.org/junit4/)
- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/)
